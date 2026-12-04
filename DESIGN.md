---
name: Poker Odds Lab
description: A home-game chip case on a phone. Play-money Texas Hold'em for friends, with study tools beside it.
colors:
  bg: "oklch(0.215 0.035 245)"
  surface: "oklch(0.255 0.04 245)"
  surface-2: "oklch(0.305 0.045 245)"
  well: "oklch(0.28 0.05 242)"
  well-hi: "oklch(0.32 0.055 240)"
  text: "oklch(0.965 0.012 90)"
  text-2: "oklch(0.84 0.025 245)"
  text-3: "oklch(0.74 0.03 245)"
  rail: "oklch(0.66 0.012 250)"
  rail-hi: "oklch(0.9 0.008 250)"
  rail-lo: "oklch(0.42 0.015 250)"
  chip-ivory: "oklch(0.93 0.03 88)"
  chip-red: "oklch(0.58 0.19 25)"
  chip-green: "oklch(0.57 0.13 155)"
  chip-blue: "oklch(0.57 0.12 245)"
  chip-black: "oklch(0.2 0.012 260)"
  on-accent: "oklch(0.22 0.035 245)"
  win: "oklch(0.8 0.15 155)"
  lose: "oklch(0.73 0.16 25)"
  card: "oklch(0.985 0.006 90)"
  card-red: "oklch(0.52 0.2 25)"
typography:
  display:
    fontFamily: "Barlow Condensed, Barlow, system-ui, sans-serif"
    fontSize: "clamp(2.5rem, 7vw, 4.25rem)"
    fontWeight: 700
    lineHeight: 1
  title:
    fontFamily: "Barlow Condensed, Barlow, system-ui, sans-serif"
    fontSize: "1.625rem"
    fontWeight: 700
    lineHeight: 1.1
  body:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.55
  ui:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 600
  caption:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
rounded:
  card: "6px"
  panel: "20px"
  rail: "36px"
  pill: "999px"
components:
  button-primary:
    backgroundColor: "{colors.chip-ivory}"
    textColor: "{colors.on-accent}"
    rounded: "{rounded.pill}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.pill}"
  table-well:
    backgroundColor: "{colors.well}"
    rounded: "{rounded.rail}"
  result-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.panel}"
---

# Poker Odds Lab design

## Overview

Chip Case: the app looks like the aluminium case friends open on poker night. The ground is matte navy vinyl, the table is a well inside a brushed-aluminium rail, and money is drawn as clay chips. It is a game first and phone first. The study tools (Odds, Hand charts, All-in or fold) share the same world but stay quiet.

## Colors

- Navy (`bg`, `surface`, `well`) is the only ground. There is no light theme.
- Chip colours carry value and nothing else: ivory 25, red 100, green 500, blue 1,000, black 5,000. Seats take red, blue, green and black in seat order.
- Ivory is the primary action. Only one ivory button shows at a time.
- `win` and `lose` appear only on hand outcomes, never as decoration.
- Body text is `text` or `text-2`. `text-3` is for captions on `bg` only; every pair meets 4.5:1.

## Typography

Barlow Condensed at weight 700 for headings, table titles, the pot and stack numbers. Barlow for everything else. Numbers use tabular figures so stacks don't jitter.

## Layout

- Phone first, built at 375px. The table is one column: other seats in a grid on top, the board and pot in the middle, your seat at the bottom.
- On phones the action tray is pinned to the bottom of the screen under the thumb. From 64rem it sits in the page flow and the hand log moves to a 16rem side column.
- The home page leads with two actions (Start a table, Play the computer). The study tools follow as row links.

## Elevation & Depth

- Flat panels use a 1px hairline ring (`--shadow-border`), not drop shadows.
- Only things you could pick up get a lift shadow: cards, chips and the primary button.
- The rail is a gradient from `rail-hi` to `rail-lo`, the only metallic surface.

## Shapes

Buttons and chips are round (pill or circle). Cards have small 6px corners. Panels use 20px, and the table rail 36px.

## Components

- **Seat**: a seat chip with initials, the name, then the stack as chip art beside the exact number. While a seat acts, its chip has a ring that drains with the turn timer.
- **ChipStack**: columns of chip edges, capped at six per column. Always aria-hidden and always beside the exact number.
- **Table centre**: five board slots (empty ones dashed) and the pot pill.
- **Action tray**: Fold (hidden when checking is free), Check or Call, quick amounts, and a Raise form with its allowed range written out.
- **Result card**: who won and each player's net, in `win` or `lose`.

## Do's and Don'ts

- Do put an exact number beside every chip drawing. The art is decoration.
- Do keep motion short and eased (`cubic-bezier(0.23, 1, 0.32, 1)`): buttons press to `scale(0.97)`, flop cards deal in 60ms apart, all under 300ms. Respect reduced motion.
- Don't add real-money language, prices or anything that suggests chips can be bought or cashed out.
- Don't use emoji or unicode glyphs as icons. Use the SVG `Icon` component.
- Don't add a second accent colour or a light theme.
