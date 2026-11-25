"use client";
import { useState } from "react";
import { RANKS, SUITS, type Card } from "@/lib/hands";
import { CardFace } from "./Card";

interface Props {
  value: Card[];
  max: number;
  /** Cards already used elsewhere (hole cards of others, board, ...). Cannot be picked. */
  used: readonly Card[];
  onChange: (cards: Card[]) => void;
  label: string;
}

export default function CardPicker({ value, max, used, onChange, label }: Props) {
  const [open, setOpen] = useState(false);
  const taken = new Set([...used, ...value]);

  return (
    <div>
      <div className="row">
        <span className="muted" style={{ minWidth: 70 }}>{label}</span>
        {value.map((c) => (
          <button key={c} type="button" className="chip" title="Remove" aria-label={`Remove ${c}`} onClick={() => onChange(value.filter((x) => x !== c))}>
            <CardFace card={c} />
          </button>
        ))}
        {value.length < max && (
          <button type="button" className="ghost" onClick={() => setOpen((o) => !o)}>
            {open ? "Close" : "Pick card"}
          </button>
        )}
        {value.length > 0 && (
          <button type="button" className="ghost" onClick={() => onChange([])}>Clear</button>
        )}
      </div>
      {open && value.length < max && (
        <div className="cardgrid">
          {SUITS.flatMap((s) =>
            RANKS.map((r) => {
              const c = r + s;
              return (
                <button
                  key={c}
                  type="button"
                  className="cardbtn"
                  disabled={taken.has(c)}
                  onClick={() => {
                    const next = [...value, c];
                    onChange(next);
                    if (next.length >= max) setOpen(false);
                  }}
                >
                  <CardFace card={c} />
                </button>
              );
            }),
          )}
        </div>
      )}
    </div>
  );
}
