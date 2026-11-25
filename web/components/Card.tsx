import { SUIT_SYMBOL, type Suit } from "@/lib/hands";

export function CardFace({ card }: { card: string }) {
  const suit = card[1] as Suit;
  return (
    <span className={`suit-${suit}`}>
      {card[0]}
      {SUIT_SYMBOL[suit] ?? card[1]}
    </span>
  );
}
