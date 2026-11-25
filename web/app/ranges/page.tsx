"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { API_URL, api, friendlyError } from "@/lib/api";
import { HAND_CLASSES, labelsToRangeText } from "@/lib/hands";
import RangeGrid from "@/components/RangeGrid";

export default function RangesPage() {
  const [text, setText] = useState("TT+, AKs");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [stats, setStats] = useState<{ combos: number; percent: number } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const seq = useRef(0);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const parse = useCallback((t: string) => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      if (!API_URL) return;
      const id = ++seq.current;
      if (!t.trim()) {
        setSelected(new Set());
        setStats({ combos: 0, percent: 0 });
        setError(null);
        return;
      }
      try {
        const r = await api.parseRange(t);
        if (id !== seq.current) return;
        setSelected(new Set(r.classes));
        setStats({ combos: r.combos, percent: r.percent });
        setError(null);
      } catch (e) {
        if (id !== seq.current) return;
        setError(friendlyError(e));
      }
    }, 250);
  }, []);

  useEffect(() => {
    parse("TT+, AKs");
    return () => { if (timer.current) clearTimeout(timer.current); };
  }, [parse]);

  const onToggle = (labels: string[], add: boolean) => {
    const next = new Set(selected);
    for (const l of labels) {
      if (add) next.add(l);
      else next.delete(l);
    }
    const t = labelsToRangeText(next);
    setSelected(next);
    setText(t);
    parse(t);
  };

  return (
    <>
      <h1>Range grid</h1>
      <p className="lead">Click or drag to select hand classes. Pairs on the diagonal, suited above, offsuit below.</p>
      <div className="grid2">
        <div className="panel">
          <RangeGrid selected={selected} onToggle={onToggle} />
        </div>
        <div className="panel">
          <label htmlFor="rt">Range text</label>
          <textarea id="rt" rows={5} style={{ width: "100%", marginTop: ".3rem" }} value={text} onChange={(e) => { setText(e.target.value); parse(e.target.value); }} className="mono" />
          <div className="row" style={{ marginTop: ".6rem" }}>
            <button type="button" className="ghost" onClick={() => { setText(""); parse(""); }}>Clear</button>
            <button type="button" className="ghost" onClick={() => { const t = labelsToRangeText(HAND_CLASSES); setText(t); parse(t); }}>All</button>
          </div>
          {stats && (
            <p>
              <strong>{stats.combos}</strong> combos, <strong>{stats.percent.toFixed(1)}%</strong> of hands, {selected.size} classes
            </p>
          )}
          {error && <div className="error" role="alert">{error}</div>}
          {!API_URL && <p className="muted">Text parsing needs the API (not configured).</p>}
        </div>
      </div>
    </>
  );
}
