"""The only place the evals import the coach package from.

``context`` and ``grounding`` are imported directly. ``llm``, ``tools`` and ``agent`` are
imported from ``pokerapi.coach`` when that module exists. Until it does, the evals use the
stand-in in ``evals._coach_fallback`` so the offline checks still run. ``SOURCES`` says which
one is in use, and live runs refuse to start while any of them is a stand-in.
"""

from __future__ import annotations

import importlib
import importlib.util
from types import ModuleType

from pokerapi.coach import context as _context
from pokerapi.coach import grounding as _grounding

HandContext = _context.HandContext
LiveHandError = _context.LiveHandError
build_context = _context.build_context
hand_summary = _context.hand_summary
redact_view = _context.redact_view

check_numbers = _grounding.check_numbers
extract_percentages = _grounding.extract_percentages
grounded_values = _grounding.grounded_values


def _load(name: str) -> tuple[ModuleType, str]:
    full = f"pokerapi.coach.{name}"
    if importlib.util.find_spec(full) is not None:
        return importlib.import_module(full), "real"
    from evals import _coach_fallback

    return _coach_fallback, "fallback"


llm, _llm_source = _load("llm")
tools, _tools_source = _load("tools")
agent, _agent_source = _load("agent")

SOURCES = {
    "context": "real",
    "grounding": "real",
    "llm": _llm_source,
    "tools": _tools_source,
    "agent": _agent_source,
}

ChatClient = llm.ChatClient
ChatResponse = llm.ChatResponse
ToolCallRequest = llm.ToolCallRequest
OpenAICompatClient = getattr(llm, "OpenAICompatClient", None)
TOOL_SPECS = tools.TOOL_SPECS
run_coach = agent.run_coach
CoachResult = agent.CoachResult
SYSTEM_PROMPT = agent.SYSTEM_PROMPT
DEFAULT_MODEL = agent.DEFAULT_MODEL


def all_real() -> bool:
    return all(source == "real" for source in SOURCES.values()) and OpenAICompatClient is not None
