# Implementation Plan: Tie-breaking rule

**Spec:** `specs/005-tie-breaking/spec.md`
**Sibling plan:** `bicipasieros-function/specs/007-tie-breaking/plan.md`

## Technical context

- The Function computes the published order, `rank` and monthly winners. The web
  app shows them as published, except in the Altimetría view, where `app.js`
  re-sorts in the browser.
- Today the podium uses `rank` for both its layout slot (`podium__item--{rank}`:
  mobile order, step height) and its medal and place label. A repeated rank would
  put two items in one slot.
- Display rounding differs today. The browser (`Intl`, half away from zero) shows
  5,234.65 as 5,234.7. The server's `format_number` (Python float formatting) can
  show 5,234.6. "Equal as shown" needs one rounding everywhere.

## Design

### One definition of "equal as shown"

- **Rounding:** half-up on the published two-decimal value. Distance goes to 0.1 km
  and elevation to 1 m.
- **Server:** `format_number` switches to `Decimal(str(value)).quantize(...,
  ROUND_HALF_UP)`, which matches the browser's `Intl` output, so server and browser
  show the same digits.
- **Browser:** tie keys in `app.js` are the formatted strings the page shows,
  parsed back to numbers. Equal on screen then means equal in the comparison, by
  construction.
- **Function:** applies the same half-up rounding to its published values (sibling
  plan).

### Order and positions

- **Distance view:** uses the published order and `rank` unchanged, since the
  Function is the authority. `ranked("distance")` in `app.js` stops re-sorting and
  returns the snapshot order with its `rank`. Older snapshots (sequential ranks)
  therefore still display exactly as published.
- **Altimetría view:** `app.js` sorts by elevation key (descending), then distance
  key (descending), then folded name (the existing accent- and case-insensitive
  `fold`, compared by code point, the same as the Function), then athlete ID (numeric
  when numeric; missing IDs last). Athletes with equal elevation and distance keys
  share a position, and the next one is skipped.
- `leaderboard_view._athlete` adds `athlete_id` (string or `None`) to the data
  island for that fallback. Nothing else in the view model changes, and ranks are
  taken from the snapshot as today.

### Podium with shared places (FR-008)

- Layout slot comes from list position: `podium__slot--1..3` (the first three listed
  athletes) drives mobile order and step height.
- Medal and place come from rank: `podium__item--rank-N` drives the ring color and
  the "1.er lugar / 2.º lugar / 3.er lugar" label, looked up by `rank`.
- So ranks 1, 1, 3 show two gold "1.er lugar" athletes and one bronze "3.er lugar"
  athlete, and nobody is labelled 2nd, as the spec requires.
- If a tie extends beyond the third listed athlete (ranks 1, 2, 3, 3), the podium
  shows the first three listed. The other athlete in 3rd place heads the list below
  with position 3. The podium stays a three-slot layout.
- A rank above 3 can never reach the podium, because each listed athlete's rank is
  at most its position (corrected during implementation).
- The server macros and `app.js` both set these classes from the same inputs
  (index and rank).

## Constitution checks (AGENTS.md §7)

- **Does this affect the Function App or a blob contract?** Yes, semantically:
  `rank` may repeat. The fields, units and precision are unchanged. The rule is
  documented identically in both `AGENTS.md`. **Deploy this app first:** it
  displays repeated ranks correctly and still shows old snapshots as published.
- **Could it expose or overwrite credentials?** No.
- **Does it add a web-request dependency on Strava?** No.
- **Migration, backward compatibility, rollback?** None. Rolling back the web app
  after the Function deploys would show repeated ranks with the old podium, so
  roll back the Function first.
- **Which scenarios prove it?** US1 3 (podium) and FR-008 by route tests; US2 by the
  browser check with a tie fixture; US1 1, 2, 4, 5 and US3 by the Function's tests.

## Testing strategy

- **Unit:** `format_number` rounds half-up (5234.65 → "5,234.7", 0.05 → "0.1",
  48210.5 → "48,211") and matches `Intl` for those values; `athlete_id` is carried
  in athletes and `None` when absent.
- **Route:** published ranks 1, 1, 3 render two "1.er lugar" podium items with
  slot classes 1 and 2 and a "3.er lugar" item in slot 3; published ranks
  1, 2, 3, 3 put the second 3 at the top of the list with position 3; old sequential
  snapshots render unchanged; the data island carries `athlete_id`.
- **Browser (`quickstart.md`):** a tie fixture checks that Altimetría orders equal
  elevations by distance, then name; that fully equal athletes share a position with
  the next skipped; that the podium handles a shared 1st and 2nd place; and that
  switching back to Distancia restores the published order and ranks exactly.
