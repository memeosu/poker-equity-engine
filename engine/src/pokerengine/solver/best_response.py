"""Exact best response, game value and exploitability via full tree traversal."""

from __future__ import annotations

from collections.abc import Hashable, Mapping

from .cfr import CHANCE_NODE, TERMINAL, Game, GameTree, InfoSet, Node, compile_game

Strategy = Mapping[str, Mapping[Hashable, float]]


def _as_tree(game: Game | GameTree) -> GameTree:
    return game if isinstance(game, GameTree) else compile_game(game)


def _sigma(info: InfoSet, strategy: Strategy) -> list[float]:
    probs = strategy.get(info.key)
    n = len(info.actions)
    if probs is None:
        return [1.0 / n] * n
    out = [float(probs.get(a, 0.0)) for a in info.actions]
    total = sum(out)
    if total <= 0.0:
        return [1.0 / n] * n
    return [x / total for x in out]


def strategy_value(game: Game | GameTree, strategy: Strategy) -> float:
    """Expected utility of player 0 when both players follow ``strategy``.

    Information sets missing from ``strategy`` are played uniformly.
    """
    tree = _as_tree(game)
    sig = {key: _sigma(info, strategy) for key, info in tree.infosets.items()}

    def value(node: Node) -> float:
        if node.kind == TERMINAL:
            return node.u0
        if node.kind == CHANCE_NODE:
            return sum(p * value(c) for c, p in zip(node.children, node.probs, strict=True))
        assert node.info is not None
        s = sig[node.info.key]
        return sum(s[k] * value(c) for k, c in enumerate(node.children))

    return value(tree.root)


def best_response_value(game: Game | GameTree, strategy: Strategy, player: int) -> float:
    """Value (to ``player``) of a best response against the opponent's ``strategy``.

    Only the opponent's part of ``strategy`` is used.  Exact: the best response maximises
    over information sets (not nodes), so imperfect information is respected.
    """
    tree = _as_tree(game)
    sign = 1.0 if player == 0 else -1.0
    sig = {
        key: _sigma(info, strategy) for key, info in tree.infosets.items() if info.player != player
    }

    # Opponent+chance reach weight of every node of `player`, grouped by information set.
    groups: dict[str, list[tuple[Node, float]]] = {}
    stack: list[tuple[Node, float]] = [(tree.root, 1.0)]
    while stack:
        node, w = stack.pop()
        if node.kind == TERMINAL:
            continue
        if node.kind == CHANCE_NODE:
            for c, p in zip(node.children, node.probs, strict=True):
                stack.append((c, w * p))
            continue
        assert node.info is not None
        if node.player == player:
            groups.setdefault(node.info.key, []).append((node, w))
            for c in node.children:
                stack.append((c, w))
        else:
            s = sig[node.info.key]
            for k, c in enumerate(node.children):
                stack.append((c, w * s[k]))

    memo: dict[int, float] = {}
    choice: dict[str, int] = {}

    def best_action(info: InfoSet) -> int:
        if info.key in choice:
            return choice[info.key]
        totals = [0.0] * len(info.actions)
        for node, w in groups.get(info.key, []):
            for k, c in enumerate(node.children):
                totals[k] += w * value(c)
        best = max(range(len(totals)), key=lambda k: totals[k])
        choice[info.key] = best
        return best

    def value(node: Node) -> float:
        nid = id(node)
        if nid in memo:
            return memo[nid]
        if node.kind == TERMINAL:
            v = sign * node.u0
        elif node.kind == CHANCE_NODE:
            v = sum(p * value(c) for c, p in zip(node.children, node.probs, strict=True))
        else:
            assert node.info is not None
            if node.player == player:
                v = value(node.children[best_action(node.info)])
            else:
                s = sig[node.info.key]
                v = sum(s[k] * value(c) for k, c in enumerate(node.children))
        memo[nid] = v
        return v

    return value(tree.root)


def nash_conv(game: Game | GameTree, strategy: Strategy) -> float:
    """Sum of both players' best-response gains (zero-sum games)."""
    tree = _as_tree(game)
    v = strategy_value(tree, strategy)
    gain0 = best_response_value(tree, strategy, 0) - v
    gain1 = best_response_value(tree, strategy, 1) + v
    return gain0 + gain1


def exploitability(game: Game | GameTree, strategy: Strategy) -> float:
    """Exploitability in game units: the average of each player's best-response gain.

    Zero exactly at a Nash equilibrium.
    """
    return nash_conv(game, strategy) / 2.0
