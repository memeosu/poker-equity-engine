---
version: 1
slug: "web-app-tables"
primary_target: "web/app/tables"
related_targets: ["web/app/play","web/app/page.tsx"]
---

# Surface brief: the poker table and its shell

Scope: the whole web app shell, the home hub, the private-table room and lobby, and the table against the computer, restyled for a phone held upright; the study pages (Odds, Hand charts, All-in or fold) take the same world. Mode: operate.

Audience and job: 2 to 4 friends on phones, often in Telegram, at night; sit down from an invite and play. See whose turn it is, what to call, the pot and the board at a glance.

## Direction contract

THESIS: A home-game chip case, not a casino. Amounts are counted the way a kitchen-table game counts them: by chip colour. It refuses the green-felt oval with gold trim.

OWN-WORLD: Deep vinyl navy ground with a slightly lighter table well; a brushed-aluminium rail (cool grey hairline with a light top edge) frames the table and the action tray. Five clay chip colours do real jobs: ivory (25), red (100), green (500), blue (1,000), black (5,000), each with white edge inlays. Each seat owns a chip colour. Barlow for interface text, Barlow Condensed for stacks, pot and headings. Ivory chip is the primary action fill.

STORY: A friend opens the invite, takes a seat, sees the table, knows when the pointing timer ring is on them, acts from the tray under their thumb, and reads the result as chips sliding to the winner.

FIRST VIEWPORT: Phone, upright. Thin top bar: table name, blinds, play-chip note. Table well with the aluminium rail: opponents' seat chips across the top, each with name, stack as chip edges plus the number, and a countdown ring on the actor. Centre: five board slots and the pot as a chip stack with its number. Bottom of the well: your seat with your two cards large. Under it, the action tray pinned to the bottom of the screen: Fold, Check or Call, Raise with quick amounts.

FORM: Chip Case, my top-ranked grounded candidate (position 1 of 7), chosen by the user over the assigned Rulebook Diagram. seed:acb20d5817aa9147

SIGNATURE: chip-edge stacks. Every stack, bet and pot renders as columns of clay chip edges broken down by denomination, with the exact number beside it; the acting seat's chip carries a draining ring for the turn timer.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Constraints
- Keep every existing route, test id, accessible name and role used by the Playwright tests.
- Numbers stay the source of truth: chip art is decoration beside an exact figure, hidden from screen readers.
- Play money only; no casino language.
