"use client";
import { useEffect, useState } from "react";
import { API_URL, api, friendlyError, type PushFoldResponse } from "@/lib/api";
import RangeGrid from "@/components/RangeGrid";

export default function PushFoldPage() {
  const [stack, setStack] = useState(10);
  const [data, setData] = useState<PushFoldResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!API_URL) return;
    let cancelled = false;
    const t = setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const r = await api.pushfold(stack);
        if (!cancelled) setData(r);
      } catch (e) {
        if (!cancelled) setError(friendlyError(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 300);
    return () => { cancelled = true; clearTimeout(t); };
  }, [stack]);

  return (
    <>
      <h1>Push/fold Nash charts</h1>
      <p className="lead">Heads-up, small blind 0.5, big blind 1, no ante. Shade shows mixed-strategy frequency.</p>
      <div className="panel">
        <div className="row">
          <label htmlFor="stack">Effective stack</label>
          <input id="stack" className="slider" type="range" min={2} max={25} step={0.5} value={stack} onChange={(e) => setStack(Number(e.target.value))} />
          <strong>{stack} bb</strong>
          {loading && <span className="muted">Solving...</span>}
          {data?.cached && <span className="badge cached">cached</span>}
        </div>
        {error && <div className="error" role="alert">{error}</div>}
      </div>
      {data && (
        <>
          <div className="panel row">
            <span>Push: <strong>{data.push_percent.toFixed(1)}%</strong></span>
            <span>Call: <strong>{data.call_percent.toFixed(1)}%</strong></span>
            <span>Exploitability: <strong>{data.exploitability_bb.toFixed(4)} bb</strong></span>
            <span className="muted">{data.iterations.toLocaleString()} iterations, {data.elapsed_ms.toFixed(0)} ms</span>
          </div>
          <div className="grid2">
            <div className="panel">
              <h2>SB push ({data.stack_bb} bb)</h2>
              <RangeGrid freq={data.push} color={[63, 185, 80]} />
            </div>
            <div className="panel">
              <h2>BB call vs push</h2>
              <RangeGrid freq={data.call} color={[79, 156, 249]} />
            </div>
          </div>
        </>
      )}
    </>
  );
}
