"""Equity timings. Run: python bench/bench_equity.py"""

import time

from pokerengine.equity import equity


def timed(label: str, **kw) -> None:
    t = time.perf_counter()
    r = equity(**kw)
    dt = time.perf_counter() - t
    eq = r.equity[0]
    print(
        f"{label:<46} {dt:8.3f} s  [{r.method}, {r.samples:,} samples]  "
        f"p1 equity {eq:.4f} +/- {r.stderr[0]:.4f}"
    )


def main() -> None:
    timed("preflop exact HU (AcAd vs KhKs)", players=["AcAd", "KhKs"], method="exact")
    timed("preflop exact 3-way (AsAh KsKh 7d7c)", players=["AsAh", "KsKh", "7d7c"])
    timed("flop exact HU (AsKs vs QdQh, Jd7c2h)", players=["AsKs", "QdQh"], board="Jd7c2h")
    timed(
        "MC 100k HU (AhKh vs QcQd)",
        players=["AhKh", "QcQd"],
        method="montecarlo",
        iterations=100_000,
        seed=1,
    )
    timed(
        "MC 100k 6-way hands",
        players=["AhKh", "QcQd", "7s7d", "2c3c", "JhTh", "9s9d"],
        method="montecarlo",
        iterations=100_000,
        seed=1,
    )
    timed(
        "MC 100k range vs range (TT+,AKs,AQs vs 22-99,ATs+,KQs)",
        players=["TT+, AKs, AQs", "22-99, ATs+, KQs"],
        method="montecarlo",
        iterations=100_000,
        seed=1,
    )
    timed(
        "MC 100k AA vs KK ranges (all suit combos)",
        players=["AA", "KK"],
        method="montecarlo",
        iterations=100_000,
        seed=1,
    )
    timed(
        "MC 100k ~30% range vs random hand",
        players=["22+, A2s+, K9s+, QTs+, JTs, ATo+, KJo+, QJo", "random"],
        method="montecarlo",
        iterations=100_000,
        seed=1,
    )
    timed(
        "flop exact range vs range (QQ+,AKs vs JJ-77,AQs)",
        players=["QQ+, AKs", "JJ-77, AQs"],
        board="Td5c2d",
        method="exact",
    )


if __name__ == "__main__":
    main()
