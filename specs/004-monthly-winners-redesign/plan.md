# Implementation Plan: Monthly winners redesign

**Spec:** `specs/004-monthly-winners-redesign/spec.md`
**Design reference:** "Bicipasiero del Mes — propuesta (spec 004)" row of the
"Ranking Bicipasieros Redesign" canvas (approved 2026-09-30).

## Technical context

- Web app only. `cached_data.json` already carries `monthly_leaders` and
  `elevation_monthly_leaders`, including `photo_url` (Function spec 006). No
  Function change and no contract change (FR-008).
- Builds on spec 002 (shared layout, tokens, `app.js` patterns) and spec 003 (the
  `avatar` macro in `templates/_macros.html`).
- Today `athlete_of_the_month.py` builds 12 identical month dictionaries for
  distance only. It is replaced by a tested view-model function.

## Design

### View model (`leaderboard_view.build_monthly(snapshot, now)`)

Computed in `America/Panama` from the injected `now` (FR-004):

- `in_progress`: the current month's Spanish name.
- `completed`: months from last month back to January, newest first. Each has
  `month_name` and one entry per category (`distance`, `elevation`) with a `state`:
  - `winner`: name, value (km with one decimal, or m with no decimals), unit and the
    avatar fields (initials, tone, storage `photo_url`, `strava_photo_url`);
  - `no_winner`: the month key exists with a null name (everyone active already won
    that category this year);
  - `no_activity`: the month key is missing;
  - `unavailable`: the snapshot has no map for that category at all (older
    snapshots without `elevation_monthly_leaders`).
- `featured`: the first completed month (the latest), or `None` in January.
- `upcoming`: names of the months after the current one, in lower case, joined as
  Spanish text ("octubre, noviembre y diciembre"), or empty in December.
- `last_updated`: the snapshot's display time, as today.

The existing entries' `athlete_id` is not needed for display. Photos use the
spec 003 chain.

### Page structure (`templates/athlete_of_the_month.html`)

1. Hero: "Reconocimientos {year}", "Bicipasiero del Mes", subtitle, last update;
   the category switch (hidden until JavaScript runs).
2. In-progress card with the clock icon, "En curso" badge and explanation; on
   desktop, a "Ver ranking" link.
3. Featured card for the latest completed month (large avatar, 112 px on phones and
   152 px on desktop).
4. "Meses anteriores": remaining completed months; a list on phones and a 4-column
   grid of cards on desktop.
5. The upcoming-months line.

States are expressed in text (FR-007): "En curso", "Sin ganador: todos los atletas
activos ya ganaron esta categoría este año", "Sin actividad este mes",
"Categoría no disponible".

### Category switch (FR-009)

- Every completed month renders both categories on the server, each wrapped in an
  element with `data-category="distance|elevation"` and a small category label.
- With no JavaScript, both are visible, and the page is complete (FR-006).
- `app.js` sets `data-category-view="distance"` on the page container and shows
  the switch. CSS hides the other category and the now-redundant labels. The
  buttons use `aria-pressed`, and an `aria-live` region announces "Mostrando
  ganadores por altimetría". No re-rendering or data island is needed, since both
  categories are already in the markup.

### Styles (`static/css/app.css`)

New `monthly-*` components use the existing tokens only, so the spec 002 contrast
test covers them (SC-004). Breakpoints are the same as the leaderboard (768 px,
1100 px). The old `month-grid` and `month-card` rules are removed.

## Constitution checks (AGENTS.md §7)

- **Does this affect the Function App or a blob contract?** No; it reads existing
  fields.
- **Could it expose or overwrite credentials?** No; it reads `cached_data.json`
  only.
- **Does it add a web-request dependency on Strava?** No (SC-003, route test).
- **Migration, backward compatibility, rollback?** None needed. Older snapshots
  without elevation winners show "Categoría no disponible". Rollback is a revert.
- **Which scenarios prove it?** View-model unit tests for every state and date
  edge; route tests for order, both categories, copy and switch markup; browser
  checks for the switch, layout and no horizontal scroll.
- **Baseline change:** `AGENTS.md` §4 US3 (12 month cards in calendar order) and
  SC-006 are updated. All 12 months stay accounted for, but upcoming months
  collapse into one line. §9's "only distance winners are presented" question is
  resolved.

## Testing strategy

- **Unit (`test_app.py`):** `build_monthly` on fixed dates in January, September and
  December. Checks: order; in-progress month; upcoming text (three, one and zero
  months); all four category states; value formatting; photos; a previous-year
  snapshot after New Year; 12 months accounted for in every case.
- **Route:** the page shows the in-progress card first, the featured month, earlier
  months newest first, and the upcoming line; both categories in each completed
  month; state copy; switch buttons with `aria-pressed` and `hidden` until
  JavaScript runs; shared navigation still marks "Del mes"; zero Strava calls or
  blob writes.
- **Browser (`quickstart.md`):** a local preview at 320, 390 and 1440 px, light and
  dark, checking the switch, JavaScript off (both categories visible), keyboard
  focus, and no horizontal scroll.
