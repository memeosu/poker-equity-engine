# Handoff: Poker Odds Lab (poker-equity-engine)

State as of 2026-12-04, after pull request #12. Read this first, then `README.md` and `docs/API.md`.

## What it is

A poker study tool. It covers hand evaluation, equity, ranges, CFR solvers and push/fold charts. You can play
play-money heads-up against the computer or at private tables of 2 to 4 people (browser or Telegram Mini App). After a
hand you get a review and an AI hand coach that uses the engine as tools and cites a small knowledge base (RAG).

- Live site: https://poker-equity-engine.vercel.app (Vercel, `web/`)
- API: https://poker-equity-engine.onrender.com (Render free plan, Docker, `api/`; sleeps when idle, so the first
  request can take up to a minute). Health check: `GET /health`. OpenAPI docs: `/docs`.
- Database: Neon PostgreSQL with the `vector` extension (pgvector). SQLite locally.

## Ground rules (from the owner)

- Play money only. No payments and no real-money features or advice.
- Never mention Claude or any AI model in commit messages, co-author lines or pull requests. Commit author:
  `Jeremy <103117492+memeosu@users.noreply.github.com>`.
- Merge a pull request only when the owner explicitly says so. Merges are squash merges.
- Secrets (DeepSeek key, Gemini key, Telegram bot token, database URL) live only in the Render and Vercel dashboards.
  Never put them in the repo or in chat.
- Do not commit `.agents/`, `.claude/`, `skills-lock.json` or `scripts/cloud-setup.sh` (local tooling).
- Writing style in docs and UI: plain, short sentences.

## Repository map

| Path | What |
|---|---|
| `engine/` | `pokerengine`: evaluator, equity, ranges, game rules, tables, review, CFR solvers, push/fold |
| `api/src/pokerapi/` | FastAPI app: `main.py` (app, middleware, state), `settings.py` (every env var), `games.py`, `tables.py` |
| `api/src/pokerapi/coach/` | Hand coach: `agent.py` (loop, prompts), `tools.py`, `context.py` (hand summary, no hidden cards), `llm.py` (OpenAI-compatible client, DeepSeek/Gemini dialects), `providers.py` (fallback and peak routing), `citations.py`, `verify.py` (citation check), `pricing.py` (prices, peak hours) |
| `api/src/pokerapi/coach_routes.py` | Coach endpoint: checks, quotas, budget, concurrency, provider chain |
| `api/src/pokerapi/rag/` | Document search: `chunking.py`, `embed.py` (static model, NumPy), `search.py` (BM25 + vectors, RRF), `build.py`, `sync.py`, bundled `data/` and `model/potion-base-8M/` |
| `api/src/pokerapi/migrations/` | Alembic; 0004 coach guards, 0005 doc chunks (pgvector) |
| `api/evals/` | Coach eval harness (dataset, runner, judges, reports), `retrieval/` eval, `results/` published runs |
| `web/` | Next.js App Router, Tailwind, TanStack Query, Zod, Vitest, Playwright |
| `web/content/glossary.json` | Glossary (30 terms, with other names); shown on `/about` and indexed for search |
| `docs/knowledge/` | 24 original articles the coach cites (CC BY 4.0); `sources.json` lists every indexed source |
| `docs/` | API contract, plan, benchmark reports (`BENCHMARKS_*.md`), tables, Telegram setup |

## Run and test

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ./engine -e "./api[dev]"
uvicorn pokerapi.main:app --app-dir api/src --reload
cd web && npm ci && npm run dev        # with NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1 in web/.env.local
```

Checks that CI runs (`.github/workflows/ci.yml`):

```bash
cd api && python -m pytest -q tests evals/tests                       # 520 pass, 2 Postgres-only skip locally
cd api && python -m evals.run_eval --replay evals/data/fixture_run.jsonl --check
cd api && python -m pokerapi.rag.build --check                         # bundle matches docs/knowledge + glossary
cd api && python -m evals.retrieval.run --check --min-recall5 0.90
ruff check api engine && ruff format --check api
python -m pytest -q engine/tests -m "not slow"
cd web && npx tsc --noEmit && npm run lint && npx vitest run && npm run test:e2e
```

After editing `docs/knowledge/` or the glossary, run `python -m pokerapi.rag.build` (from `api/`) and commit the
regenerated `rag/data/` files. After changing API schemas, regenerate `web/openapi.json` and
`web/lib/api-schema.gen.ts` (see `web/package.json`).

## Configuration in production

All settings and defaults are documented in `api/src/pokerapi/settings.py` and the `api/README.md` table.

Render (API) environment:
- Secrets: `DATABASE_URL`, `COACH_API_KEY` or `DEEPSEEK_API_KEY`, `GEMINI_API_KEY` (set on 2026-12-04),
  `TELEGRAM_BOT_TOKEN`.
- `ALLOWED_ORIGINS` (the Vercel site). `TRUST_PROXY=1` should be set, because Render adds one proxy hop and
  `PROXY_HOPS` defaults to 1. Without it, every request seems to come from the proxy's address and the per-address
  limits are shared by everyone. Confirm it is set in the dashboard.
- Coach limits use the defaults: 8 questions per hand, 30 per game per day, 60 per address per day, $2 daily budget,
  6 answered at once, 45 s deadline. `COACH_ENABLED=0` is the kill switch.
- `COACH_PEAK_PREFER_FALLBACK` (default 1). During DeepSeek's peak hours (01:00-04:00 and 06:00-10:00 UTC, weekdays)
  it asks Gemini first.

Vercel (web): `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_TELEGRAM_APP_URL`.

## How the coach works (short)

1. The route refuses a live hand (409) and checks the kill switch, the rate limit, the quotas and the budget, in that
   order. It then takes a concurrency slot and writes a `pending` row to `coach_questions` before any model call.
2. The provider chain picks the model. Off-peak: DeepSeek (`deepseek-flash`, thinking on, effort high), then
   Gemini (`gemini-2.5-flash`). At peak: Gemini first. Credit or key errors (401/402/403) skip DeepSeek for 10 minutes.
   A 400 is never hidden. Gemini answers cost $0 in the ledger.
3. The agent loop (at most 6 rounds) calls tools: `review_hand`, `equity`, `parse_range`, `pushfold_chart`,
   `search_docs`. An empty reply is retried once.
4. After the answer: percentages are checked against tool outputs (`unverified_numbers`). Unknown `[S<n>]` refs are
   dropped. `verify.py` scores each cited sentence against its passage and moves or removes weak citations.
5. The answer, tokens and cost are written to the row. One log line per question records `provider=primary|fallback`.

Gemini specifics handled in `llm.py`: no DeepSeek `thinking` option, `reasoning_effort` instead, tool calls'
`extra_content` (thought signatures) echoed back, and a parameterless tool sent without `parameters`.

## Evaluations and results

- `docs/BENCHMARKS_LLM.md`: six DeepSeek configurations, 190 questions, prompts v1 and v2. Guardrails held
  everywhere, with 0 leaks in 2,280 answers.
- `docs/BENCHMARKS_RAG.md`: retrieval on 84 questions (hybrid recall@5 94.0%) and three live coach runs on the 40
  concept questions. Unsupported citations went 7.4% → 2.7% → 0.8%; judge 4.85.
- Live runs cost money. A 40-question concept run costs about ¥1.4 to ¥1.7 (about $0.20 to $0.25) off-peak,
  including the judges. Run off-peak. The harness stops on billing errors and can resume. Example:
  `cd api && python -m evals.run_eval --models deepseek-flash --thinking on --effort high --categories concept_question --record evals/runs/x.jsonl --summary evals/runs/x.summary.json`
  then copy the run into `evals/results/` and regenerate with `python -m evals.rag_report ...` (see `api/evals/README.md`).
- Gemini can be evaluated with `--base-url <gemini url> --dialect gemini --api-key-env GEMINI_API_KEY --free`.

## Open items and caveats

- **Gemini has not been called live yet.** The fallback is tested only with fakes. Check it during the next weekday
  peak window: the Render log should show `provider=fallback`. Alternatively, set `COACH_API_KEY` to a fake value
  briefly, ask one question, then restore the key.
- **DeepSeek balance was about ¥2.62 ($0.37)** on 2026-12-04. Top up before any further live evals.
- The eval recording does not store the citation verifier's removed and moved counts, so the v3c gain is not split
  between the verifier, the wider passages and the search changes. Adding those fields to the runner and running an
  ablation is the next measurement.
- The judge (deepseek-v4-pro) has not been checked against human labels (`api/evals/data/human_labels.jsonl` is
  empty; `python -m evals.label`).
- Retrieval: the glossary's other names were written after some misses had been seen, so the glossary gain is
  optimistic. The BM25 weight of 2 newly misses rq-072. Still missed: rq-061, rq-067, rq-074, rq-082.
- The citation check removes or moves about 8% of supported citations and catches about 43% of unsupported ones on
  the calibration set (`api/evals/results/verifier-calibration-2026-12-04.json`). Rerun
  `python -m evals.calibrate_verifier` if the bundle changes a lot.
- Automatic Copilot code review still runs on pull requests. The owner can turn it off at github.com → Settings →
  Copilot → Code review. No ruleset in this repo requests it.
- The cloud development environment's network allowlist includes `poker-equity-engine.onrender.com` for live checks.
- Tool-generated pull request descriptions get a footer that the owner removes by hand.

## Suggested next steps

These are aimed at AI engineer and forward deployed engineer roles, in order:

1. Tracing and a monitoring dashboard (Langfuse or OpenTelemetry). Show cost per day, p95 latency, fallback rate,
   errors and citation-check changes.
2. Thumbs up/down and "this is wrong" on coach answers, stored in the database. Flagged answers become eval questions.
3. Human labels for about 50 answers and citations, with the judge's agreement rate reported.
4. An MCP server exposing `equity`, `pushfold_chart`, `review_hand` and `search_docs`.
5. Streamed answers with tool progress in the coach panel.
6. Routing simple questions to a cheaper setting, proved by the eval. Then an ablation of the RAG changes (needs credit).
