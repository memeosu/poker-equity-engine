# Poker Equity Engine + Solver — Build Plan

## Goal
A deployed, benchmarked poker analysis tool for a big-tech SWE portfolio:
- Fast 7-card hand evaluator
- Equity calculator: hand vs hand, range vs range (exact enumeration + Monte Carlo)
- Game-theory solvers: CFR+ on Kuhn & Leduc poker (verified against known values), and a
  heads-up NLHE preflop push/fold Nash solver (169x169 equity matrix)
- FastAPI backend with caching; Next.js + TypeScript frontend on Vercel
- CI, tests, and a README with measured benchmarks

Scope: analysis/education only. No real-money play, no bet placement, no connection to any
gambling site or prediction market.

## Repo layout
```
engine/   Python package `pokerengine` (src layout, pyproject, pytest)
  src/pokerengine/
    cards.py       card/deck encoding (int 0..51), parsing "As", "Td"
    evaluator.py   7-card evaluator (lookup-table based), rank -> category
    ranges.py      range parser: "TT+, AKs, A5s-A2s, KQo", combos, card removal
    equity.py      exact enumeration + Monte Carlo (NumPy-vectorized), range vs range
    solver/
      cfr.py       generic CFR / CFR+ over an abstract Game interface
      kuhn.py      Kuhn poker game  (known value: -1/18 for player 1)
      leduc.py     Leduc hold'em game
      pushfold.py  HU push/fold Nash for stack depth S (bb), uses equity matrix
  tests/
  bench/          benchmark scripts, results written to docs/BENCHMARKS.md
api/      FastAPI app: /equity, /ranges/parse, /solve/pushfold, /solve/{kuhn,leduc}
          LRU cache (Redis optional), input validation, pytest + httpx tests
web/      Next.js (App Router) + TypeScript UI: card picker, range grid (13x13),
          equity results, push/fold chart heatmap. Deploys to Vercel.
.github/workflows/ci.yml   ruff + pytest (engine, api), web lint/build
```

## Milestones
- M1 Engine core: cards, evaluator, ranges. Evaluator verified on all 7-card category counts
  (exhaustive 133,784,560 combos test is optional/slow-marked; spot tests always run).
  Benchmark evals/sec.
- M2 Equity: exact for hand-vs-hand preflop/flop/turn, Monte Carlo with seed + std error,
  range vs range with card removal. Verify known values (AA vs KK ~ 81.9%/18.1% pre-flop).
- M3 Solvers: CFR+ Kuhn converges to game value -1/18 (exploitability < 1e-3);
  Leduc exploitability decreasing; push/fold Nash at 10bb produces sensible chart.
- M4 API: endpoints, validation, cache, tests, benchmark cache hit vs miss latency.
- M5 Web: UI, calls API, deploy config for Vercel (API hosted separately, e.g. Render/Fly).
- M6 CI + README (architecture diagram, benchmarks, tradeoffs, "what I'd change at scale").

## Engineering rules
- Python 3.11+, type hints, ruff clean, pytest. No heavy deps beyond numpy (+ numba optional).
- Every claim in README is backed by a number in docs/BENCHMARKS.md produced by a script.
- Small, focused commits.
