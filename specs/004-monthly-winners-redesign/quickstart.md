# Quickstart: verify the monthly winners page

Use a local preview (see spec 002 `quickstart.md`) whose snapshot has distance and
elevation winners for most completed months, one month with `name: null`, one
missing month, and some winners with and without photos.

| # | Check | Result (2026-09-30) |
| --- | --- | --- |
| 1 | Desktop layout matches the mockup (FR-006) | Pass: in-progress card, featured August winner, earlier months in 4 columns, upcoming line. Featured text was re-aligned to sit centered beside the photo |
| 2 | Switch to Altimetría (US1 2, FR-009) | Pass: every month shows its elevation winner in metres; `aria-pressed` updates; "Mostrando ganadores por altimetría" announced |
| 3 | Phone layout, light and dark (FR-006) | Pass at 390 px: list rows with month, avatar, name and value |
| 4 | No horizontal scroll (FR-006) | Pass at 390 px (375/375) and 320 px (305/305) |
| 5 | Without JavaScript (FR-009) | Pass: switch hidden, both categories shown with labels |
| 6 | State copy (US2) | Pass: "Sin ganador…" for a null-name month, "Sin actividad este mes." for a missing month |
| 7 | Photos (FR-002) | Pass: Strava photo, storage photo and initials all appear |

Known limitation: with JavaScript disabled, a photo that fails to load shows the
browser's broken-image icon over the initials, because the fallback is an inline
`onerror` handler. With JavaScript enabled (all normal visits) it falls back
cleanly.
