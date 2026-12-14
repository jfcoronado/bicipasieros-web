# Quickstart: verify the redesign in a browser

## Run a local preview without Azure or Strava

Create a throwaway script outside the repository that sets placeholder settings,
replaces `load_cached_data` in `app` and `athlete_of_the_month` with a function
returning a fixed snapshot, and calls `app.run(port=8765)`. Vary the snapshot to
cover: 14 athletes, 100 athletes, 0 athletes, and `last_updated` 25 minutes vs 5
hours ago. Never point the preview at the production storage account.

## Checklist

| # | Check | How | Result (2026-09-30) |
| --- | --- | --- | --- |
| 1 | No horizontal scroll (FR-002) | Pages in 390 px and 320 px frames; compare `scrollWidth` with `clientWidth` | Pass after fix: both Strava button variants were showing; theme-visibility rules now win |
| 2 | Phone layout matches mockup (FR-001, US1) | Visual, light and dark | Pass: header, totals, switch, podium steps, rows with bars, join, tab bar |
| 3 | Desktop layout matches mockup (FR-001) | Visual at ~1390 px | Pass after fix: the separate "Vs. líder" column truncated names, so the bar moved under the name |
| 4 | Long names on phones | 320 px frame | Pass after fix: names wrap to two lines instead of truncating |
| 5 | Metric switch (FR-004, US2 1) | Click Altimetría / Distancia | Pass: podium, rows, positions, values, bars and `aria-pressed` update |
| 6 | Search (FR-005, US2 2–3) | Type "rodriguez", then "zzz", then clear | Pass: accent-insensitive match with real position, podium hidden, "1 atleta encontrado" announced, no-results message, full list restored |
| 7 | Speed with 100 athletes (SC-003) | Time 20 switches and searches in the page | Pass on a laptop: max 27 ms, average 21 ms. Not measured on a mid-range phone |
| 8 | Theme follows the device and toggle is remembered (FR-008) | Device in dark mode; click the toggle twice | Pass: default dark, toggle saves `light`/`dark`, button label updates |
| 9 | Monthly page shares the look (US4 4, SC-006) | Open `/athlete_of_the_month` | Pass: shared header, tab bar with "Del mes" current, 12 cards, no horizontal scroll |
| 10 | Accessible names (US4 5) | Accessibility tree, interactive elements | Pass after fix: logo link now labelled "Bicipasieros, inicio" |
| 11 | Stale warning (FR-008a) | 5-hour-old snapshot | Covered by route tests; visually checked through test markup only |
| 12 | Without JavaScript (FR-014) | Server HTML | Covered by route tests: podium, rows, totals and navigation are in the HTML; controls ship `hidden` |
| 13 | Native share sheet (FR-011) | Phone with share sheet | Not run: needs a real phone. The WhatsApp fallback link is verified by route tests |
| 14 | Keyboard-only use and screen reader (US4 5) | Real device | Not run beyond the accessibility tree; repeat on a phone before or after release |

Repeat items 1–2, 8 and 13–14 on a real phone after deploying.
