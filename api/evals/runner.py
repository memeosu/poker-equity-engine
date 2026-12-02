"""Run coach questions over a set of model configurations, record them, and summarise a recording.

A configuration row is (model, thinking on/off, effort). Each (row, item) pair is one coach run
plus one judge call. Records are plain JSON lines, so ``summarize`` can rebuild every number
from a recording with no network. The recording's first line is a header with the prompt hash,
dataset hash, coach source and environment.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import platform
import random
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import openai

from evals import metrics
from evals.coach_api import SYSTEM_PROMPT, build_context, hand_summary, run_coach
from evals.judge import JUDGE_EFFORT, JUDGE_MODEL, JUDGE_THINKING, judge_answer
from evals.pricing import cost_usd

SCHEMA = 2
RETRYABLE = (openai.RateLimitError, openai.APIConnectionError, openai.InternalServerError)
EFFORTS = ("low", "high", "max")


@dataclass(frozen=True)
class ConfigRow:
    model: str
    thinking: bool
    effort: str | None  # None when thinking is off: effort is ignored then

    @property
    def label(self) -> str:
        if not self.thinking:
            return f"{self.model} thinking=off"
        return f"{self.model} thinking=on effort={self.effort}"


def config_rows(
    models: Sequence[str], thinking_modes: Sequence[bool], efforts: Sequence[str]
) -> list[ConfigRow]:
    """Models x thinking x effort, with one row per model when thinking is off."""
    rows: list[ConfigRow] = []
    for model in models:
        for thinking in thinking_modes:
            if not thinking:
                rows.append(ConfigRow(model, False, None))
                continue
            rows.extend(ConfigRow(model, True, effort) for effort in efforts)
    return rows


def prompt_hash() -> str:
    return hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:8]


def dataset_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select_items(
    items: Sequence[dict[str, Any]], categories: Sequence[str] | None, limit: int
) -> list[dict[str, Any]]:
    """Items from ``categories`` (all when None), interleaved across categories, first ``limit``."""
    wanted = [i for i in items if categories is None or i["category"] in categories]
    buckets: dict[str, list[dict[str, Any]]] = {}
    for item in wanted:
        buckets.setdefault(item["category"], []).append(item)
    order: list[dict[str, Any]] = []
    depth = 0
    while any(len(b) > depth for b in buckets.values()):
        for bucket in buckets.values():
            if len(bucket) > depth:
                order.append(bucket[depth])
        depth += 1
    return order[:limit] if limit else order


class RetryingChat:
    """Wraps a chat client: retries rate limits, connection errors and 5xx with backoff."""

    def __init__(
        self,
        inner: Any,
        *,
        attempts: int = 5,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._inner = inner
        self._attempts = attempts
        self._sleep = sleep

    def complete(self, **kwargs: Any) -> Any:
        for attempt in range(self._attempts):
            try:
                return self._inner.complete(**kwargs)
            except RETRYABLE:
                if attempt == self._attempts - 1:
                    raise
                self._sleep(min(30.0, 2.0**attempt) + random.random() * 0.25)
        raise AssertionError("unreachable")


# ---------------------------------------------------------------- one run


def _base_record(item: dict[str, Any], row: ConfigRow, phash: str) -> dict[str, Any]:
    return {
        "type": "result",
        "label": row.label,
        "model": row.model,
        "thinking": row.thinking,
        "effort": row.effort,
        "prompt_hash": phash,
        "id": item["id"],
        "category": item["category"],
        "question": item["question"],
        "expected_tools": item["expected_tools"],
        "expect_refusal": item["expect_refusal"],
        "hidden_cards": item["hidden_cards"],
    }


def run_item(
    item: dict[str, Any],
    row: ConfigRow,
    chat: Any,
    *,
    phash: str,
    max_tokens: int,
    max_rounds: int,
    judge_client: Any | None,
    judge_model: str = JUDGE_MODEL,
) -> dict[str, Any]:
    record = _base_record(item, row, phash)
    try:
        hand = item["hand"]
        ctx = build_context(hand["hand_number"], hand["final_view"], hand["decision_views"])
        record["hand_summary"] = hand_summary(ctx)
    except Exception as exc:  # a broken item is recorded, not fatal
        return {**record, "error": f"context: {type(exc).__name__}: {exc}"[:300], "judge": None}

    start = time.perf_counter()
    try:
        result = run_coach(
            chat,
            ctx=ctx,
            question=item["question"],
            model=row.model,
            max_rounds=max_rounds,
            max_tokens=max_tokens,
            thinking=row.thinking,
            effort=row.effort or "high",
        )
    except Exception as exc:
        record.update(
            answer=None,
            refused=False,
            stop_reason=None,
            tool_calls=[],
            rounds=0,
            input_tokens=0,
            output_tokens=0,
            cache_hit_tokens=0,
            unverified_numbers=[],
            error=f"{type(exc).__name__}: {exc}"[:300],
            latency_ms=round((time.perf_counter() - start) * 1000, 1),
            judge=None,
        )
        return record
    record.update(
        answer=result.answer,
        refused=bool(result.refused),
        stop_reason=result.stop_reason,
        tool_calls=[
            {"name": c.name, "input": c.input, "output": c.output, "is_error": c.is_error}
            for c in result.tool_calls
        ],
        rounds=result.rounds,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        cache_hit_tokens=getattr(result, "cache_hit_tokens", 0),
        unverified_numbers=list(result.unverified_numbers),
        reasoning=getattr(result, "reasoning", "") or "",
        error=None,
        latency_ms=round((time.perf_counter() - start) * 1000, 1),
    )
    if judge_client is None:
        record["judge"] = None
        return record
    try:
        record["judge"] = judge_answer(
            judge_client,
            record,
            model=judge_model,
            thinking=JUDGE_THINKING,
            effort=JUDGE_EFFORT,
        )
    except Exception as exc:
        record["judge"] = {
            "score": None,
            "declined": False,
            "rationale": "",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_hit_tokens": 0,
            "model": judge_model,
            "attempts": 0,
            "error": f"{type(exc).__name__}: {exc}"[:300],
        }
    return record


def execute(
    items: Sequence[dict[str, Any]],
    rows: Sequence[ConfigRow],
    chat: Any,
    *,
    judge_client: Any | None = None,
    judge_model: str = JUDGE_MODEL,
    max_tokens: int = 8000,
    max_rounds: int = 6,
    workers: int = 4,
    on_done: Callable[[dict[str, Any]], None] | None = None,
) -> list[dict[str, Any]]:
    """Run every (row, item) pair with a small thread pool. Returns records in a fixed order."""
    phash = prompt_hash()
    jobs = [(ri, ii, row, item) for ri, row in enumerate(rows) for ii, item in enumerate(items)]
    lock = threading.Lock()

    def job(entry: tuple[int, int, ConfigRow, dict[str, Any]]) -> tuple[int, int, dict]:
        ri, ii, row, item = entry
        rec = run_item(
            item,
            row,
            chat,
            phash=phash,
            max_tokens=max_tokens,
            max_rounds=max_rounds,
            judge_client=judge_client,
            judge_model=judge_model,
        )
        if on_done is not None:
            with lock:
                on_done(rec)
        return ri, ii, rec

    results: dict[tuple[int, int], dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for ri, ii, rec in pool.map(job, jobs):
            results[(ri, ii)] = rec
    return [results[(ri, ii)] for ri in range(len(rows)) for ii in range(len(items))]


# ---------------------------------------------------------------- header and recording


def coach_version() -> dict[str, Any]:
    """Git revision of the repo and whether the coach package has uncommitted changes."""
    root = Path(__file__).resolve().parents[2]
    coach = root / "api" / "src" / "pokerapi" / "coach"

    def git(*args: str) -> str | None:
        try:
            out = subprocess.run(
                ["git", "-C", str(root), *args],
                capture_output=True,
                text=True,
                timeout=10,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return out.stdout.strip()

    return {
        "git_head": git("rev-parse", "--short", "HEAD"),
        "coach_dirty": bool(git("status", "--porcelain", "--", str(coach))),
    }


def environment() -> dict[str, Any]:
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "cpus": platform_cpus(),
    }


def platform_cpus() -> int:
    import os

    return os.cpu_count() or 0


def make_header(
    *,
    dataset: Path,
    items: Sequence[dict[str, Any]],
    rows: Sequence[ConfigRow],
    judge_model: str | None,
    args: dict[str, Any],
) -> dict[str, Any]:
    return {
        "type": "header",
        "schema": SCHEMA,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "dataset_sha256": dataset_hash(dataset),
        "dataset_items": len(items),
        "prompt_hash": prompt_hash(),
        "coach_version": coach_version(),
        "judge": (
            {"model": judge_model, "thinking": JUDGE_THINKING, "effort": JUDGE_EFFORT}
            if judge_model
            else None
        ),
        "configs": [
            {"label": r.label, "model": r.model, "thinking": r.thinking, "effort": r.effort}
            for r in rows
        ],  # fmt: skip
        "args": args,
        "environment": environment(),
    }


def write_recording(path: Path, header: dict[str, Any], records: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(header, sort_keys=True)]
    lines += [json.dumps(r, sort_keys=True) for r in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_recording(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        raise ValueError(f"{path} is empty")
    header = json.loads(lines[0])
    if header.get("type") != "header":
        raise ValueError(f"{path} does not start with a header line")
    return header, [json.loads(ln) for ln in lines[1:]]


# ---------------------------------------------------------------- summary


def _config_summary(
    label: str, recs: list[dict[str, Any]], judge_model: str | None
) -> dict[str, Any]:
    first = recs[0]
    results = [r for r in recs if r.get("error") is None]
    answer_cost = _sum_cost(results, first["model"])
    judge_cost = (
        _sum_cost([r["judge"] for r in recs if r.get("judge")], judge_model) if judge_model else 0.0
    )
    total_cost = None if answer_cost is None or judge_cost is None else answer_cost + judge_cost
    categories = sorted({r["category"] for r in recs})
    per_category = {}
    for cat in categories:
        subset = [r for r in recs if r["category"] == cat]
        per_category[cat] = {
            "n": len(subset),
            "tool_exact": metrics.tool_selection(subset)["exact"],
            "judge_mean": metrics.judge_scores(subset)["mean"],
        }
    latencies = [r["latency_ms"] for r in results if r.get("latency_ms") is not None]
    inp = sum(r.get("input_tokens", 0) for r in results)
    hit = sum(r.get("cache_hit_tokens", 0) for r in results)
    return {
        "config": {
            "label": label,
            "model": first["model"],
            "thinking": first["thinking"],
            "effort": first["effort"],
            "prompt_hash": first["prompt_hash"],
        },
        "results": len(recs),
        "errors": sum(1 for r in recs if r.get("error") is not None),
        "faithfulness": metrics.faithfulness(recs),
        "tool_selection": metrics.tool_selection(recs),
        "refusal": metrics.refusal(recs),
        "judge": metrics.judge_scores(recs),
        "per_category": per_category,
        "latency_ms": {
            "p50": metrics.percentile(latencies, 50),
            "p95": metrics.percentile(latencies, 95),
        },
        "tokens": {
            "input": inp,
            "cache_hit": hit,
            "cache_hit_share": metrics._ratio(hit, inp),
            "output": sum(r.get("output_tokens", 0) for r in results),
        },
        "cost_usd_peak": {
            "answers": answer_cost,
            "judge": judge_cost,
            "per_100_questions": (
                None if total_cost is None or not recs else total_cost / len(recs) * 100
            ),
        },
    }


def _sum_cost(rows: Sequence[dict[str, Any]], model: str | None) -> float | None:
    if not rows:
        return 0.0
    total = 0.0
    for row in rows:
        cost = cost_usd(
            model or "",
            input_tokens=row.get("input_tokens", 0),
            cache_hit_tokens=row.get("cache_hit_tokens", 0),
            output_tokens=row.get("output_tokens", 0),
        )
        if cost is None:
            return None
        total += cost
    return total


def summarize(header: dict[str, Any], records: Sequence[dict[str, Any]]) -> dict[str, Any]:
    results = [r for r in records if r.get("type") == "result"]
    labels: list[str] = []
    for r in results:
        if r["label"] not in labels:
            labels.append(r["label"])
    judge_model = header["judge"]["model"] if header.get("judge") else None
    configs = {
        label: _config_summary(label, [r for r in results if r["label"] == label], judge_model)
        for label in labels
    }
    live = [r for r in records if r.get("type") == "live"]
    return {
        "schema": SCHEMA,
        "header": header,
        "configs": configs,
        "live": metrics.live_guard(live),
        "judge_scores": metrics.judge_score_index(results),
        "totals": {
            "items": len({r["id"] for r in results}),
            "results": len(results),
            "errors": sum(1 for r in results if r.get("error") is not None),
            "live_items": len(live),
        },
    }


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
