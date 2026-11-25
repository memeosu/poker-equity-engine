"use client";
import { useState } from "react";
import { API_URL, api, friendlyError, type ToyGame, type ToyResponse, type ToyVariant } from "@/lib/api";
import ExploitChart from "@/components/ExploitChart";

const MAX_ITERS: Record<ToyGame, number> = { kuhn: 20000, leduc: 2000 };

export default function SolversPage() {
  const [game, setGame] = useState<ToyGame>("kuhn");
  const [variant, setVariant] = useState<ToyVariant>("cfr+");
  const [iterations, setIterations] = useState(1000);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [res, setRes] = useState<ToyResponse | null>(null);

  const max = MAX_ITERS[game];

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      setRes(await api.toy({ game, variant, iterations: Math.min(iterations, max) }));
    } catch (e) {
      setRes(null);
      setError(friendlyError(e));
    } finally {
      setLoading(false);
    }
  };

  const infosets = res ? Object.keys(res.strategy).sort() : [];
  const actions = res ? [...new Set(infosets.flatMap((k) => Object.keys(res.strategy[k] ?? {})))] : [];

  return (
    <>
      <h1>CFR solvers</h1>
      <p className="lead">Counterfactual regret minimisation on Kuhn and Leduc poker.</p>
      <div className="panel">
        <div className="row">
          <label htmlFor="game">Game</label>
          <select id="game" value={game} onChange={(e) => { const g = e.target.value as ToyGame; setGame(g); setIterations((i) => Math.min(i, MAX_ITERS[g])); }}>
            <option value="kuhn">Kuhn</option>
            <option value="leduc">Leduc</option>
          </select>
          <label htmlFor="variant">Variant</label>
          <select id="variant" value={variant} onChange={(e) => setVariant(e.target.value as ToyVariant)}>
            <option value="cfr">CFR</option>
            <option value="cfr+">CFR+</option>
          </select>
          <label htmlFor="it">Iterations (max {max.toLocaleString()})</label>
          <input id="it" type="number" min={1} max={max} value={iterations} onChange={(e) => setIterations(Math.min(max, Math.max(1, Number(e.target.value) || 1)))} style={{ width: 110 }} />
          <button type="button" onClick={run} disabled={loading || !API_URL}>{loading ? "Solving..." : "Solve"}</button>
        </div>
        {error && <div className="error" role="alert">{error}</div>}
      </div>
      {res && (
        <>
          <div className="panel row">
            <span>Game value: <strong>{res.game_value.toFixed(5)}</strong></span>
            <span>Exploitability: <strong>{res.exploitability.toExponential(3)}</strong></span>
            <span className="muted">{res.iterations.toLocaleString()} iterations, {res.elapsed_ms.toFixed(0)} ms</span>
          </div>
          <div className="panel">
            <h2>Exploitability</h2>
            <ExploitChart curve={res.curve} />
          </div>
          <div className="panel" style={{ overflowX: "auto" }}>
            <h2>Average strategy</h2>
            <table>
              <thead>
                <tr><th>Infoset</th>{actions.map((a) => <th key={a} className="num">{a}</th>)}</tr>
              </thead>
              <tbody>
                {infosets.map((k) => (
                  <tr key={k}>
                    <td className="mono">{k}</td>
                    {actions.map((a) => {
                      const p = res.strategy[k]?.[a];
                      return <td key={a} className="num">{p === undefined ? "" : p.toFixed(3)}</td>;
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
