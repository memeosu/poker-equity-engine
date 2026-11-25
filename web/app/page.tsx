"use client";
import { useMemo, useState } from "react";
import { API_URL, api, friendlyError, type EquityMethod, type EquityResponse } from "@/lib/api";
import { hasDuplicates, type Card } from "@/lib/hands";
import CardPicker from "@/components/CardPicker";

type Mode = "hand" | "range";
interface Player { mode: Mode; cards: Card[]; text: string }

const emptyPlayer = (): Player => ({ mode: "hand", cards: [], text: "" });
const pct = (x: number) => (x * 100).toFixed(2);

export default function EquityPage() {
  const [players, setPlayers] = useState<Player[]>([emptyPlayer(), emptyPlayer()]);
  const [board, setBoard] = useState<Card[]>([]);
  const [method, setMethod] = useState<EquityMethod>("auto");
  const [iterations, setIterations] = useState(100000);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<EquityResponse | null>(null);

  const update = (i: number, patch: Partial<Player>) =>
    setPlayers((ps) => ps.map((p, j) => (j === i ? { ...p, ...patch } : p)));

  const holeUsed = (skip: number) => players.flatMap((p, j) => (j === skip || p.mode !== "hand" ? [] : p.cards));
  const allUsed = useMemo(() => [...players.flatMap((p) => (p.mode === "hand" ? p.cards : [])), ...board], [players, board]);

  const problem = useMemo(() => {
    for (const [i, p] of players.entries()) {
      if (p.mode === "hand" && p.cards.length !== 2) return `Player ${i + 1} needs exactly 2 cards.`;
      if (p.mode === "range" && !p.text.trim()) return `Player ${i + 1} needs a range.`;
    }
    if (board.length === 1 || board.length === 2) return "Board must have 0, 3, 4 or 5 cards.";
    if (hasDuplicates(allUsed)) return "Duplicate cards selected.";
    return null;
  }, [players, board, allUsed]);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.equity({
        players: players.map((p) => (p.mode === "hand" ? p.cards.join("") : p.text.trim())),
        board: board.join(""),
        method,
        ...(method !== "exact" ? { iterations } : {}),
      });
      setResult(res);
    } catch (e) {
      setResult(null);
      setError(friendlyError(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <h1>Equity calculator</h1>
      <p className="lead">Hand vs hand or range vs range, exact enumeration or Monte Carlo.</p>

      <div className="panel">
        <h2>Players</h2>
        {players.map((p, i) => (
          <div key={i} style={{ marginBottom: "1rem" }}>
            <div className="row" style={{ marginBottom: ".4rem" }}>
              <strong>Player {i + 1}</strong>
              <button type="button" className={`ghost${p.mode === "hand" ? " active" : ""}`} onClick={() => update(i, { mode: "hand" })}>Hand</button>
              <button type="button" className={`ghost${p.mode === "range" ? " active" : ""}`} onClick={() => update(i, { mode: "range" })}>Range</button>
              {players.length > 2 && (
                <button type="button" className="ghost" onClick={() => setPlayers((ps) => ps.filter((_, j) => j !== i))}>Remove</button>
              )}
            </div>
            {p.mode === "hand" ? (
              <CardPicker label="Cards" value={p.cards} max={2} used={[...holeUsed(i), ...board]} onChange={(cards) => update(i, { cards })} />
            ) : (
              <input type="text" aria-label={`Player ${i + 1} range`} placeholder="e.g. TT+, AKs, A5s-A2s, KQo" value={p.text} onChange={(e) => update(i, { text: e.target.value })} />
            )}
          </div>
        ))}
        {players.length < 6 && (
          <button type="button" className="ghost" onClick={() => setPlayers((ps) => [...ps, emptyPlayer()])}>Add player</button>
        )}
      </div>

      <div className="panel">
        <h2>Board</h2>
        <CardPicker label="Board" value={board} max={5} used={allUsed.filter((c) => !board.includes(c))} onChange={setBoard} />
        <p className="muted" style={{ marginBottom: 0 }}>
          {board.length === 0 ? "Preflop" : board.length < 3 ? "Pick at least 3 cards (flop)" : board.length === 3 ? "Flop" : board.length === 4 ? "Turn" : "River"}
        </p>
      </div>

      <div className="panel">
        <div className="row">
          <span className="muted">Method</span>
          {(["auto", "exact", "montecarlo"] as const).map((m) => (
            <button key={m} type="button" className={`ghost${method === m ? " active" : ""}`} onClick={() => setMethod(m)}>
              {m === "montecarlo" ? "Monte Carlo" : m}
            </button>
          ))}
          {method !== "exact" && (
            <>
              <label htmlFor="iters">Iterations</label>
              <input id="iters" type="number" min={1000} max={2000000} step={1000} value={iterations} onChange={(e) => setIterations(Math.min(2000000, Math.max(1, Number(e.target.value) || 1)))} style={{ width: 120 }} />
            </>
          )}
          <button type="button" onClick={run} disabled={loading || !!problem || !API_URL}>
            {loading ? "Calculating..." : "Calculate"}
          </button>
        </div>
        {problem && <p className="muted" style={{ marginBottom: 0 }}>{problem}</p>}
        {error && <div className="error" role="alert">{error}</div>}
      </div>

      {result && (
        <div className="panel">
          <div className="row" style={{ marginBottom: ".6rem" }}>
            <h2 style={{ margin: 0 }}>Results</h2>
            <span className="badge">{result.method}</span>
            {result.cached && <span className="badge cached">cached</span>}
            <span className="muted">{result.elapsed_ms.toFixed(1)} ms</span>
            <span className="muted">{result.samples.toLocaleString()} samples</span>
            {result.board && <span className="muted">board {result.board}</span>}
          </div>
          <table>
            <thead>
              <tr><th>Player</th><th>Hand / range</th><th className="num">Equity %</th><th className="num">Win %</th><th className="num">Tie %</th><th className="num">± stderr</th><th className="num">Samples</th><th>Method</th></tr>
            </thead>
            <tbody>
              {result.equity.map((eq, i) => (
                <tr key={i}>
                  <td>{i + 1}</td>
                  <td className="mono">{result.players[i]}</td>
                  <td className="num"><strong>{pct(eq)}</strong></td>
                  <td className="num">{pct(result.win[i] ?? 0)}</td>
                  <td className="num">{pct(result.tie[i] ?? 0)}</td>
                  <td className="num">{pct(result.stderr[i] ?? 0)}</td>
                  <td className="num">{result.samples.toLocaleString()}</td>
                  <td>{result.method}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
