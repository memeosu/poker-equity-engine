"""Generic counterfactual regret minimisation (CFR, CFR+, chance-sampled MCCFR).

The solvers work on any two-player, zero-sum, finite extensive-form game that implements the
:class:`Game` interface.  The game is compiled once into an explicit :class:`GameTree`
(nodes + information sets), after which every iteration is a plain traversal of that tree.
Pure Python, no third-party dependencies.

Conventions
-----------
* Players are ``0`` and ``1``.  :data:`CHANCE` (``-1``) marks chance nodes.
* Utilities are stored from player 0's perspective (``u1 == -u0``).
* Information-set keys must be globally unique (they must encode which player acts).
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from collections.abc import Callable, Hashable, Sequence
from typing import Any

CHANCE = -1

TERMINAL = 0
CHANCE_NODE = 1
PLAYER_NODE = 2


class Game(ABC):
    """Abstract two-player zero-sum extensive-form game with chance and imperfect information.

    States are opaque (ideally immutable) objects.  Chance outcomes are applied with
    :meth:`apply` exactly like player actions; the outcome object plays the role of the action.
    """

    num_players: int = 2

    @abstractmethod
    def initial_state(self) -> Any:
        """Return the root state."""

    @abstractmethod
    def is_terminal(self, state: Any) -> bool:
        """Return True if no more actions or chance events follow ``state``."""

    @abstractmethod
    def utility(self, state: Any, player: int) -> float:
        """Payoff to ``player`` at terminal ``state`` (must be zero-sum)."""

    @abstractmethod
    def current_player(self, state: Any) -> int:
        """Return 0 or 1 for the acting player, or :data:`CHANCE` at chance nodes."""

    @abstractmethod
    def chance_outcomes(self, state: Any) -> Sequence[tuple[Hashable, float]]:
        """Return ``(outcome, probability)`` pairs at a chance node."""

    @abstractmethod
    def legal_actions(self, state: Any) -> Sequence[Hashable]:
        """Legal actions at a player node, in a fixed order."""

    @abstractmethod
    def infoset_key(self, state: Any, player: int) -> str:
        """Information-set key for ``player`` at ``state`` (globally unique across players)."""

    @abstractmethod
    def apply(self, state: Any, action: Hashable) -> Any:
        """Return the successor state after a player action or chance outcome."""


class InfoSet:
    """Regret / strategy storage for one information set."""

    __slots__ = ("key", "player", "actions", "regret", "delta", "strat_sum", "sigma", "nodes")

    def __init__(self, key: str, player: int, actions: Sequence[Hashable]) -> None:
        n = len(actions)
        self.key = key
        self.player = player
        self.actions = list(actions)
        self.regret = [0.0] * n
        self.delta = [0.0] * n
        self.strat_sum = [0.0] * n
        self.sigma = [1.0 / n] * n
        self.nodes: list[Node] = []

    def refresh(self) -> None:
        """Recompute the current strategy by regret matching."""
        pos = [r if r > 0.0 else 0.0 for r in self.regret]
        total = sum(pos)
        n = len(pos)
        if total > 0.0:
            self.sigma = [p / total for p in pos]
        else:
            self.sigma = [1.0 / n] * n

    def average(self) -> list[float]:
        """Normalised average strategy (uniform if never reached)."""
        total = sum(self.strat_sum)
        n = len(self.strat_sum)
        if total > 0.0:
            return [s / total for s in self.strat_sum]
        return [1.0 / n] * n


class Node:
    """Explicit game-tree node."""

    __slots__ = ("kind", "player", "u0", "children", "probs", "info")

    def __init__(self, kind: int) -> None:
        self.kind = kind
        self.player = CHANCE
        self.u0 = 0.0
        self.children: list[Node] = []
        self.probs: list[float] = []
        self.info: InfoSet | None = None


class GameTree:
    """A compiled game: root node plus all information sets."""

    def __init__(self, root: Node, infosets: dict[str, InfoSet], num_nodes: int) -> None:
        self.root = root
        self.infosets = infosets
        self.num_nodes = num_nodes
        self.by_player: tuple[list[InfoSet], list[InfoSet]] = ([], [])
        for info in infosets.values():
            self.by_player[info.player].append(info)

    def reset(self) -> None:
        """Zero all regrets and strategy sums."""
        for info in self.infosets.values():
            n = len(info.actions)
            info.regret = [0.0] * n
            info.delta = [0.0] * n
            info.strat_sum = [0.0] * n
            info.sigma = [1.0 / n] * n


def compile_game(game: Game) -> GameTree:
    """Expand ``game`` into an explicit :class:`GameTree` (no state deduplication)."""
    infosets: dict[str, InfoSet] = {}
    count = 0

    def build(state: Any) -> Node:
        nonlocal count
        count += 1
        if game.is_terminal(state):
            node = Node(TERMINAL)
            u0 = float(game.utility(state, 0))
            u1 = float(game.utility(state, 1))
            if abs(u0 + u1) > 1e-9:
                raise ValueError("game is not zero-sum")
            node.u0 = u0
            return node
        player = game.current_player(state)
        if player == CHANCE:
            node = Node(CHANCE_NODE)
            for outcome, prob in game.chance_outcomes(state):
                node.children.append(build(game.apply(state, outcome)))
                node.probs.append(float(prob))
            if abs(sum(node.probs) - 1.0) > 1e-9:
                raise ValueError("chance probabilities must sum to 1")
            return node
        node = Node(PLAYER_NODE)
        node.player = player
        actions = list(game.legal_actions(state))
        key = game.infoset_key(state, player)
        info = infosets.get(key)
        if info is None:
            info = infosets[key] = InfoSet(key, player, actions)
        elif info.player != player or info.actions != actions:
            raise ValueError(f"inconsistent information set {key!r}")
        info.nodes.append(node)
        node.info = info
        for action in actions:
            node.children.append(build(game.apply(state, action)))
        return node

    root = build(game.initial_state())
    return GameTree(root, infosets, count)


Hook = Callable[["CFR", int], None]


class CFR:
    """Full-traversal CFR / CFR+ on a compiled game tree.

    ``variant="cfr"``: simultaneous updates, raw regrets, uniform averaging (vanilla CFR).
    ``variant="cfr+"``: alternating updates, regret matching+ (regrets floored at 0) and
    linear averaging (iteration ``t`` weighted by ``t``).  ``alternating`` and
    ``linear_averaging`` may be overridden.

    The solver stores its state inside the :class:`GameTree`, so never share one tree between
    two solvers (pass the :class:`Game` instead, or call :meth:`GameTree.reset`).
    """

    def __init__(
        self,
        game: Game | GameTree,
        variant: str = "cfr+",
        alternating: bool | None = None,
        linear_averaging: bool | None = None,
    ) -> None:
        if variant not in ("cfr", "cfr+"):
            raise ValueError("variant must be 'cfr' or 'cfr+'")
        self.tree = game if isinstance(game, GameTree) else compile_game(game)
        self.variant = variant
        self.plus = variant == "cfr+"
        self.alternating = self.plus if alternating is None else alternating
        self.linear = self.plus if linear_averaging is None else linear_averaging
        self.t = 0

    def iterate(self) -> None:
        """Run one CFR iteration."""
        self.t += 1
        root = self.tree.root
        if self.alternating:
            for p in (0, 1):
                self._walk(root, 1.0, 1.0, 1.0, p)
                self._commit(self.tree.by_player[p])
        else:
            self._walk(root, 1.0, 1.0, 1.0, -1)
            self._commit(self.tree.by_player[0])
            self._commit(self.tree.by_player[1])

    def run(self, iterations: int, hooks: Sequence[Hook] = (), hook_every: int = 1) -> None:
        """Run ``iterations`` iterations, calling each hook as ``hook(solver, t)`` every
        ``hook_every`` iterations (after the iteration completes)."""
        for _ in range(iterations):
            self.iterate()
            if hooks and self.t % hook_every == 0:
                for hook in hooks:
                    hook(self, self.t)

    def _commit(self, infosets: list[InfoSet]) -> None:
        plus = self.plus
        for info in infosets:
            reg, dl = info.regret, info.delta
            if plus:
                info.regret = [r + d if r + d > 0.0 else 0.0 for r, d in zip(reg, dl, strict=True)]
            else:
                info.regret = [r + d for r, d in zip(reg, dl, strict=True)]
            info.delta = [0.0] * len(dl)
            info.refresh()

    def _walk(self, node: Node, pi0: float, pi1: float, pc: float, upd: int) -> float:
        kind = node.kind
        if kind == TERMINAL:
            return node.u0
        if kind == CHANCE_NODE:
            total = 0.0
            for child, p in zip(node.children, node.probs, strict=True):
                total += p * self._walk(child, pi0, pi1, pc * p, upd)
            return total
        info = node.info
        assert info is not None
        p = node.player
        sig = info.sigma
        walk = self._walk
        utils: list[float] = []
        if p == 0:
            for k, child in enumerate(node.children):
                utils.append(walk(child, pi0 * sig[k], pi1, pc, upd))
        else:
            for k, child in enumerate(node.children):
                utils.append(walk(child, pi0, pi1 * sig[k], pc, upd))
        nu = 0.0
        for k, u in enumerate(utils):
            nu += sig[k] * u
        if upd == -1 or upd == p:
            if p == 0:
                cf, mine, sign = pi1 * pc, pi0, 1.0
            else:
                cf, mine, sign = pi0 * pc, pi1, -1.0
            w = float(self.t) if self.linear else 1.0
            delta, ssum = info.delta, info.strat_sum
            for k, u in enumerate(utils):
                delta[k] += sign * cf * (u - nu)
                ssum[k] += w * mine * sig[k]
        return nu

    # -- results -------------------------------------------------------------------------

    def average_strategy(self) -> dict[str, dict[Hashable, float]]:
        """Average strategy: infoset key -> {action: probability}."""
        return {
            key: dict(zip(info.actions, info.average(), strict=True))
            for key, info in self.tree.infosets.items()
        }

    def current_strategy(self) -> dict[str, dict[Hashable, float]]:
        """Current (last-iterate) regret-matching strategy."""
        return {
            key: dict(zip(info.actions, info.sigma, strict=True))
            for key, info in self.tree.infosets.items()
        }


class ChanceSamplingCFR(CFR):
    """Chance-sampled MCCFR: one sampled chance path per iteration, all player actions.

    Uses alternating updates.  ``variant`` / ``linear_averaging`` behave as in :class:`CFR`.
    """

    def __init__(
        self,
        game: Game | GameTree,
        variant: str = "cfr+",
        seed: int | None = None,
        linear_averaging: bool | None = None,
    ) -> None:
        super().__init__(game, variant, alternating=True, linear_averaging=linear_averaging)
        self.rng = random.Random(seed)

    def iterate(self) -> None:
        """Run one sampled iteration (updates both players, alternating)."""
        self.t += 1
        for p in (0, 1):
            self._sample(self.tree.root, 1.0, 1.0, p)
            self._commit(self.tree.by_player[p])

    def _sample(self, node: Node, p_me: float, p_opp: float, upd: int) -> float:
        """Return expected utility (player 0 view) along the sampled chance path.

        ``p_me`` / ``p_opp`` are the reach probabilities of the updating player and the
        opponent (chance excluded, since it is sampled).
        """
        kind = node.kind
        if kind == TERMINAL:
            return node.u0
        if kind == CHANCE_NODE:
            child = self.rng.choices(node.children, weights=node.probs)[0]
            return self._sample(child, p_me, p_opp, upd)
        info = node.info
        assert info is not None
        sig = info.sigma
        utils: list[float] = []
        if node.player == upd:
            for k, child in enumerate(node.children):
                utils.append(self._sample(child, p_me * sig[k], p_opp, upd))
        else:
            for k, child in enumerate(node.children):
                utils.append(self._sample(child, p_me, p_opp * sig[k], upd))
        nu = 0.0
        for k, u in enumerate(utils):
            nu += sig[k] * u
        if node.player == upd:
            sign = 1.0 if upd == 0 else -1.0
            delta = info.delta
            for k, u in enumerate(utils):
                delta[k] += sign * p_opp * (u - nu)
        else:
            w = float(self.t) if self.linear else 1.0
            ssum = info.strat_sum
            for k in range(len(sig)):
                ssum[k] += w * p_opp * sig[k]
        return nu
