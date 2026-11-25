"""Evaluator throughput: scalar and batched, 5/6/7 cards. Run: python bench/bench_evaluator.py"""

import time

import numpy as np

from pokerengine.evaluator import evaluate, evaluate_batch


def main() -> None:
    rng = np.random.default_rng(0)
    n_batch = 2_000_000
    n_scalar = 300_000
    for k in (5, 6, 7):
        cards = np.argsort(rng.random((n_batch, 52)), axis=1)[:, :k].astype(np.uint8)
        evaluate_batch(cards[:1000])  # warm up
        best = 0.0
        for _ in range(3):
            t = time.perf_counter()
            evaluate_batch(cards)
            best = max(best, n_batch / (time.perf_counter() - t))
        hands = [list(map(int, r)) for r in cards[:n_scalar]]
        best_s = 0.0
        for _ in range(3):
            t = time.perf_counter()
            for h in hands:
                evaluate(h)
            best_s = max(best_s, n_scalar / (time.perf_counter() - t))
        print(f"{k}-card  batch: {best:>12,.0f} evals/s   scalar: {best_s:>10,.0f} evals/s")


if __name__ == "__main__":
    main()
