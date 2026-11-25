"use client";
import { useRef } from "react";
import { gridLabel } from "@/lib/hands";

interface Props {
  /** Selected class labels (editable mode) */
  selected?: ReadonlySet<string>;
  onToggle?: (labels: string[], add: boolean) => void;
  /** Heatmap mode: label -> frequency 0..1 */
  freq?: Record<string, number>;
  color?: [number, number, number];
}

export default function RangeGrid({ selected, onToggle, freq, color = [79, 156, 249] }: Props) {
  const drag = useRef<{ add: boolean } | null>(null);
  const editable = !!onToggle && !!selected;

  const apply = (label: string) => {
    if (!drag.current || !onToggle) return;
    onToggle([label], drag.current.add);
  };

  const cells = [];
  for (let r = 0; r < 13; r++) {
    for (let c = 0; c < 13; c++) {
      const label = gridLabel(r, c);
      const f = freq?.[label];
      const isSel = selected?.has(label) ?? false;
      const style = f !== undefined ? { background: `rgba(${color[0]},${color[1]},${color[2]},${(0.08 + 0.92 * f).toFixed(3)})` } : undefined;
      cells.push(
        <div
          key={label}
          data-label={label}
          className={`rcell${r === c ? " pair" : ""}${isSel ? " sel" : ""}${f !== undefined ? " hm" : ""}${editable ? " clickable" : ""}`}
          style={style}
          title={f !== undefined ? `${label}: ${(f * 100).toFixed(0)}%` : label}
          onPointerDown={editable ? (e) => {
            e.preventDefault();
            (e.target as Element).releasePointerCapture?.(e.pointerId);
            drag.current = { add: !isSel };
            apply(label);
          } : undefined}
          onPointerEnter={editable ? () => apply(label) : undefined}
        >
          {label}
        </div>,
      );
    }
  }
  return (
    <div
      className="rgrid"
      onPointerUp={() => { drag.current = null; }}
      onPointerLeave={() => { drag.current = null; }}
    >
      {cells}
    </div>
  );
}
