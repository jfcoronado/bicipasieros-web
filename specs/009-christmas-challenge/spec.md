# Christmas challenge page (Reto Navideño)

**Status:** Implemented
**Created:** 2026-11-23
**Sibling spec:** `bicipasieros-function/specs/012-distance-challenges/spec.md`

## Intent

Show the Reto Navideño (most kilometres from 1 to 31 December 2026, Panama time)
on its own Christmas-themed page, announce it on the leaderboard, and name the
winner when it ends.

## User stories

### US1 — Follow the challenge (P1)

1. Given a published challenge, when a visitor opens `/reto`, then the page shows
   its name and year, dates, its state (`Empieza en N días`, `Quedan N días`,
   `¡Último día!`, `Reto terminado`), totals, the leader (or the winner once it
   ended) and every participant with rank, photo or initials, kilometres, rides and
   elevation, in the published order.
2. Given a challenge with no standings, then the page invites athletes to get ready.
3. Given no published challenge, then the page says there are no challenges.
4. The state uses today's Panama date.

### US2 — Discover it (P2)

1. Given a published challenge, then the leaderboard shows a banner linking to
   `/reto`, and both menus gain a link to it. Without one, neither appears.

### US3 — Christmas theme (P2)

1. A challenge with theme `navidad` is shown with a festive look (pine green, red
   and gold, lights and falling snow) that meets AA contrast in both themes and
   stops animating when the visitor prefers reduced motion.

## Requirements

- **FR-001** `challenges` is optional; a malformed value hides the banner and menu
  link (one logged error) and makes `/reto` the 503 unavailable page.
- **FR-002** Page requests make no Strava calls and no cache writes.
- **FR-003** Copy stays in Spanish; the layout works at phone widths.
