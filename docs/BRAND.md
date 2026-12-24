# Katori brand

A **katori** is the small steel bowl of an Indian kitchen, and a measure people use every day. In lower case it is the unit, with a capital the app.

**Slogan:** Snap the plate, see what's left.
**In one sentence:** Take a photo of your food; the day shows what you ate and what is left to eat.

## Idea: steel and beet
A home kitchen: brushed steel bowls, one strong food colour. The screens are quiet steel grey so that the food photos are the only colourful thing, plus one accent, beet. Beet marks **what you can press and your protein**, nothing else.

## Colours
| Role | Dark | Light |
|---|---|---|
| ground | `#131718` | `#EEF1F0` |
| panel | `#1B2021` | `#FFFFFF` |
| raised (menus, sheets) | `#252B2C` | `#FFFFFF` with a line |
| line · strong line | `#2E3637` · `#5A6665` | `#D5DBDA` · `#8A9695` |
| text | `#EEF2F1` | `#171C1D` |
| quiet text | `#9CA8A7` | `#586463` |
| **beet**, the accent | `#E8588A` | `#B3245C` |
| text on beet | `#1A0A11` | `#FFFFFF` |
| ok: confirmed, saved | `#6CC08B` | `#25764A` |
| warn: over a limit, not sent yet | `#E5A93D` | `#8A5A00` |
| bad: failed, delete | `#F0705A` | `#B3341F` |

- Web and phone follow the system's light or dark setting; dark is the one shown in screenshots. The camera screen is always dark. All text pairs above reach 4.5 : 1 on ground and panel (measured); the lines don't, so never write in them.
- Colour never carries meaning alone: there is always a word or a shape with it.

## Shapes
- **Rings:** a bowl seen from above. A 10 px track in *line*, the filled part starting at the top, round ends. Protein is beet; calories, carbs and fat are *text* colour. Over 100 %: the ring is full and the words below say "120 over" in *warn*.
- **Confidence dot**, 8 px, by fill: full = sure, half = fairly sure, outline = not sure. Always *text* colour.
- **Estimate** is a dashed outline tag in quiet text; **confirmed** a tick in *ok*.
- Photos: 4:3, corners 12 px, no filters, no text on top of the food. Panels 10 px, buttons 8 px. Flat, no shadows except under menus and sheets.

## Type
**Anek Latin** (Ek Type, SIL Open Font License 1.1), one variable font for everything, bundled as WOFF2 (web) and TTF (Android). It comes from an Indian type foundry and has a Devanagari sister, should Hindi names come later.
- Big numbers ("66 g protein left"): weight 600, width 85, 44–64 px. Titles 600, 20–24 px. Text 400, 15–16 px, line height 1.45. Small 13 px, never less.
- Numbers in columns must line up: use tabular figures; if the font file has none, right-align the numbers in a fixed-width column.
- Fallback: `system-ui, sans-serif`.

## Icon
A steel bowl from above: a thick light ring (`#DDE3E2`) on dark steel (`#1F2627`), three quarters of its inside edge filled in beet (`#E8588A`) as the day's progress, the last quarter empty. No food, no letter, no face, no camera. At 24 px only the ring and the beet arc remain. Android: adaptive icon, one-colour version = ring and arc.

## Motion
Rings fill once in 400 ms when a result arrives; numbers change without counting up. The rest is 150 ms fades. With "reduce motion" nothing moves.

## Voice
Short, plain, never judging. "46 g protein left", not "You're falling behind!". Food is never good, bad, clean or a cheat. No exclamation marks, no emoji, no praise for eating less.

## Avoid
- A carrot, leaf, apple, heart, fork and knife, flexed arm or scales; green as the main colour.
- One colour per nutrient, coloured bars beside headings, glows, gradients, glass, serif headlines.
- The sibling apps' looks: ink blue with coral (Hourloft), oxblood with lamp amber (Plugway), warm black with orange (PingBuddy), blue on blue-black (WebYard), aubergine with peach and serifs (Humloft), cocoa with pink and round letters (Meme Server).
