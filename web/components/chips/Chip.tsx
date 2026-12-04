/**
 * Chip Case: amounts drawn as clay chips, the way a home game counts them by colour.
 * Every drawing here is decoration beside an exact number, so it is hidden from screen readers.
 */

export type ChipColour = "ivory" | "red" | "green" | "blue" | "black";

/** Chip values, largest first. Ivory 25, red 100, green 500, blue 1,000, black 5,000. */
export const DENOMINATIONS: readonly { value: number; colour: ChipColour }[] = [
  { value: 5000, colour: "black" },
  { value: 1000, colour: "blue" },
  { value: 500, colour: "green" },
  { value: 100, colour: "red" },
  { value: 25, colour: "ivory" },
];

/** Each seat owns a chip colour, in seat order. */
export const SEAT_COLOURS: readonly ChipColour[] = ["red", "blue", "green", "black"];

export const seatColour = (seat: number): ChipColour => SEAT_COLOURS[seat % SEAT_COLOURS.length] ?? "red";

/** Fewest chips for an amount, largest first. Whatever is left under 25 is not drawn. */
export function breakdown(amount: number): { colour: ChipColour; count: number }[] {
  let left = Math.max(0, Math.floor(amount));
  const out: { colour: ChipColour; count: number }[] = [];
  for (const d of DENOMINATIONS) {
    const count = Math.floor(left / d.value);
    if (count > 0) {
      out.push({ colour: d.colour, count });
      left -= count * d.value;
    }
  }
  return out;
}

/** The most chips drawn in one column; a taller pile is capped so a big stack stays compact. */
export const COLUMN_CAP = 6;

interface StackProps {
  amount: number;
  size?: "sm" | "md";
}

/** An amount as columns of chip edges, one column per colour. Draws nothing for zero. */
export function ChipStack({ amount, size = "md" }: StackProps) {
  const cols = breakdown(amount);
  if (cols.length === 0) return null;
  return (
    <span className={`chipstack ${size}`} aria-hidden="true">
      {cols.map(({ colour, count }) => (
        <span key={colour} className="col" data-c={colour}>
          {Array.from({ length: Math.min(count, COLUMN_CAP) }, (_, i) => (
            <span key={i} className="edge" />
          ))}
        </span>
      ))}
    </span>
  );
}

interface SeatChipProps {
  colour: ChipColour;
  /** One or two letters shown in the chip's centre. */
  label: string;
  /** Share of the turn timer left, from 1 to 0, while this seat is acting. */
  timer?: number | null;
  size?: "sm" | "md" | "lg";
}

/** A seat marker drawn as the top of a clay chip, with a draining ring while the seat acts. */
export function SeatChip({ colour, label, timer = null, size = "md" }: SeatChipProps) {
  const acting = timer !== null;
  return (
    <span
      className={`seatchip ${size}${acting ? " acting" : ""}`}
      data-c={colour}
      style={acting ? ({ "--p": Math.max(0, Math.min(1, timer)) } as React.CSSProperties) : undefined}
      aria-hidden="true"
    >
      <span className="face">{label}</span>
    </span>
  );
}

/** The brand mark: one red chip. */
export function ChipMark() {
  return <span className="seatchip mark" data-c="red" aria-hidden="true"><span className="face" /></span>;
}

/** Initials for a seat chip: the first letter of one or two words. */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  const letters = words.length > 1 ? words.slice(0, 2).map((w) => w.charAt(0)).join("") : (words[0] ?? "?").slice(0, 2);
  return letters.toUpperCase();
}
