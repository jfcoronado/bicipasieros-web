# Quickstart: verify ties in a browser

Run a throwaway local preview (see spec 002 `quickstart.md`) whose snapshot
publishes shared ranks, for example: two athletes at 5,234.61 and 5,234.64 km with
rank 1 and 1; the next at rank 3; two athletes with equal distance and elevation
at rank 4 and 4; two at 0 km and 0 m at rank 6 and 6. Give two athletes elevations
that show as the same metre (48,210 and 48,210.4 m).

| # | Check | Result (2026-09-30) |
| --- | --- | --- |
| 1 | Distancia: shared 1st place on the podium (US1 3, FR-008) | Pass: two "1.er lugar" athletes with gold rings and equal steps, "3.er lugar" in the third slot, nobody in 2nd |
| 2 | Distancia keeps the published order and positions (FR-007) | Pass: rows show 4, 4, 6, 6 as published |
| 3 | Altimetría: equal shown elevation ordered by distance, then name (US2 1, FR-003) | Pass: 48,210 and 48,210.4 m share "2.º lugar", listed alphabetically because their distances also show as equal |
| 4 | Altimetría: shared positions skip the next number (FR-002) | Pass: 1, 2, 2, then 4 |
| 5 | JavaScript rule matches the spec outside the browser | Pass: the ranking functions from `app.js` were run in Node on a tie fixture (Altimetría: 1, 2, 2, 4, 5, 6, 6; Distancia unchanged) |
