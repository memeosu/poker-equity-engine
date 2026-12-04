import Link from "next/link";
import { PlayingCard } from "@/components/Card";
import { ChipStack, SeatChip } from "@/components/chips/Chip";
import Icon from "@/components/Icon";

const TOOLS = [
  { href: "/odds", name: "Odds", hint: "Each hand's chance to win, worked out exactly or by simulation." },
  { href: "/ranges", name: "Hand charts", hint: "Pick from the 169 starting hands and see how much of the deck that is." },
  { href: "/pushfold", name: "All-in or fold", hint: "Short-stack charts from a heads-up equilibrium." },
];

/** A still picture of a table in play. Decoration only: the names and cards are made up. */
function SampleTable() {
  const seats = [
    { name: "Ana", colour: "red", stack: 8650, timer: 0.62 },
    { name: "Ben", colour: "blue", stack: 12400, timer: null },
    { name: "Cleo", colour: "green", stack: 6200, timer: null },
  ] as const;
  return (
    <div className="hub-table" aria-hidden="true">
      <div className="rail">
        <div className="well">
          <div className="seats" style={{ gridTemplateColumns: "repeat(3, minmax(0, 1fr))" }}>
            {seats.map((s) => (
              <div key={s.name} className={`seat${s.timer !== null ? " acting" : ""}`}>
                <SeatChip colour={s.colour} label={s.name.slice(0, 1)} timer={s.timer} />
                <div className="who">
                  <span className="name">{s.name}</span>
                  <span className="stack"><ChipStack amount={s.stack} size="sm" />{s.stack.toLocaleString("en-US")}</span>
                </div>
              </div>
            ))}
          </div>
          <div className="center">
            <div className="board">
              {["Qh", "Jd", "4s"].map((c) => <PlayingCard key={c} card={c} size="sm" />)}
              <span className="pcard sm empty" />
              <span className="pcard sm empty" />
            </div>
            <span className="pot"><span className="label">Pot</span><ChipStack amount={1200} />1,200</span>
          </div>
          <div className="seat mine">
            <div className="cards">
              <PlayingCard card="As" />
              <PlayingCard card="Kd" />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function HomePage() {
  return (
    <div className="hub">
      <section className="hub-hero" aria-labelledby="hub-title">
        <div>
          <h1 id="hub-title">Deal your friends in.</h1>
          <p className="lead">
            Texas Hold&rsquo;em for two to four players with free play chips. Start a table, send the link, and play
            from any phone, Telegram included.
          </p>
          <div className="hub-actions">
            <Link href="/tables" className="btn large">Start a table</Link>
            <Link href="/play" className="btn-secondary large">Play the computer</Link>
          </div>
          <p className="hub-note">No sign-up: you pick a name when you sit down. Chips cannot be bought or cashed out.</p>
        </div>
        <SampleTable />
      </section>

      <section aria-labelledby="tools-title">
        <h2 id="tools-title">Study between hands</h2>
        <p className="muted mt-1">The same engine that deals the cards works out the odds.</p>
        <div className="tools mt-4">
          {TOOLS.map((t) => (
            <Link key={t.href} href={t.href} className="row-link">
              <span>
                <b>{t.name}</b>
                <span className="caption">{t.hint}</span>
              </span>
              <span className="text-ink-3"><Icon name="chevron" /></span>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
