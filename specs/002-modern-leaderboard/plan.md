# Implementation Plan: Modern leaderboard redesign

**Spec:** `specs/002-modern-leaderboard/spec.md`
**Design reference:** "Ranking Bicipasieros Redesign" mockup (approved 2026-09-30)

## Technical context

- Python 3.12, Flask, Jinja. No new Python or JavaScript dependencies and no build
  step. The existing pull-to-refresh script from cdnjs stays.
- Today each template inlines its own `<style>` and `<script>`; there is no
  `static/` folder, and the deploy workflow zips only named files, so **new files
  must be added to `.github/workflows/main_bicipasieros.yml`** or production will
  serve 404s.
- `athlete_of_the_month.py` hard-codes the athlete image base URL. The same URL is
  needed for leaderboard avatars, so it moves to one constant (still hard-coded;
  configurability stays an open question).
- `cached_data.json` is read exactly as today (FR-015).

## Design

### Files

| File | Change |
| --- | --- |
| `templates/base.html` (new) | Document shell: head (meta, manifest, fonts, stylesheet, theme bootstrap script), header with logo, desktop top bar, mobile bottom tab bar, `{% block content %}` |
| `templates/index.html` | Rewritten to extend `base.html`: freshness line, totals, metric switch, podium, search, rows, connect section, desktop sidebar, JSON data island |
| `templates/athlete_of_the_month.html` | Extends `base.html`; its 12-card content and logo fallback stay as today (Q1) |
| `static/css/app.css` (new) | Design tokens for light and dark, layout for phone (<768 px) and desktop, components |
| `static/js/app.js` (new) | Theme toggle, metric switch, search, share, pull-to-refresh init |
| `static/img/` (new) | Strava's official connect button and required attribution assets |
| `leaderboard_view.py` (new) | Pure functions building the page's view model from a snapshot |
| `athlete_of_the_month.py` | Import the shared image-URL helper instead of its own copy |
| `app.py` | `home()` passes the view model; manifest colors updated to the new tokens |
| `.github/workflows/main_bicipasieros.yml` | Zip `leaderboard_view.py` and `static/` |

A separate `leaderboard_view.py` is a small new layer; the constitution asks for a
recorded need. The need: totals, initials, bar lengths and freshness are the logic
the success criteria measure (SC-004, SC-007), and pure functions can be unit
tested without Flask or templates. Keeping them in `app.py` would mix them with
routes and OAuth.

### View model (`leaderboard_view.py`)

`build_leaderboard(snapshot, now)` returns:

- `athletes`: snapshot rows in snapshot order (ties keep that order), each with
  `rank`, `name`, `activities`, `distance`, `elevation` (missing → 0), `initials`
  (first letter of first and last word, uppercased; a non-letter falls back to the
  first two characters), `photo_url` (baseline FR-011 naming rule), `tone`
  (0–4, from a stable hash of the name, selecting one of five avatar color pairs),
  and `pct_distance` / `pct_elevation` (bar length vs the leader, minimum 3%).
- `totals`: sums of distance (km, 0 decimals), rides, elevation (thousands of m,
  1 decimal) and the athlete count (FR-006).
- `freshness`: `display` (the snapshot string as today), `relative` (e.g. "hace 25
  min", "hace 3 h", "hace 2 días", or `None`), and `stale` (`True` when older than
  3 hours). The snapshot string is parsed as `%Y-%m-%d %I:%M %p` in
  `America/Panama`; `N/A` or any parse failure gives `relative=None, stale=False`
  (FR-007, FR-008a).
- `recent_winners`: the latest completed month and the three before it from
  `monthly_leaders`, newest first, with Spanish month names; missing or nameless
  months are marked as having no winner (US5 scenario 3).

`now` is injected so tests can pin time. Number formatting (`5,234.6`) happens in a
Jinja filter using Panama's conventions (period decimal, comma thousands) so
server and client output match.

### Rendering and interactivity

- **Server-first (FR-014):** the server renders the full distance-sorted page:
  podium, rows, totals and navigation work without JavaScript.
- **Data island:** the athlete list is also embedded as
  `<script type="application/json" id="ranking-data">{{ athletes|tojson }}</script>`.
  Jinja's `tojson` escapes `<`, `>` and `&`, so names cannot break out of the tag.
- **Metric switch and search (FR-004, FR-005):** `app.js` re-sorts the data,
  recomputes positions and bars, and re-renders the podium and rows by cloning
  `<template>` elements and setting `textContent`. It never uses `innerHTML` with
  data. The switch buttons use `aria-pressed`, and the results count is announced
  via an `aria-live` region. Search folds accents with `normalize('NFD')`.
- **Theme (FR-008):** CSS custom properties on `:root`, overridden by
  `@media (prefers-color-scheme: dark)` for `:root:not([data-theme="light"])` and by
  `:root[data-theme="dark"]`. A tiny inline script in `<head>` reads the saved
  choice from `localStorage` (inside `try/catch`) and sets `data-theme` before first
  paint; the toggle saves it. If storage fails, the device setting applies.
- **Avatars (FR-008b):** colored initials are always rendered; the photo `<img>`
  sits on top with `alt=""` and removes itself on `error`, revealing the initials.
- **Share (FR-011):** `navigator.share({title, text, url})` when available, else
  open the existing `wa.me` URL.
- **Stale warning (FR-008a):** when `stale`, the freshness line shows the text
  "Datos con retraso" with an amber icon instead of the green dot.
- **Breakpoints:** phone layout below 768 px (bottom tab bar, podium steps, stacked
  rows); desktop at 768 px and above (top bar, podium cards, table grid, sidebar
  from 1100 px).
- **Monthly page:** extends `base.html`; its existing card markup is restyled with
  the shared tokens, and its behavior is unchanged.

### Strava branding and consent (FR-010, FR-010a, FR-010b)

Done in T001; details in `research.md`. The mockup's "Conectar con Strava" text
buttons become Strava's official button image, orange on the light theme and white
on dark, 48 px tall, linking to `/authorize`. The desktop top bar keeps a compact
text link "Únete" that scrolls to the connect section, so only the official button
starts OAuth from the page body. Directly under each official button, a small
Spanish notice reads: "Al conectar, tu nombre y tus totales aparecerán públicamente
en este ranking." A footer shows the "Powered by Strava" logo (black on light,
white on dark) at 16 px tall.

## Constitution checks (AGENTS.md §7)

- **Does this affect the Function App or a blob contract?** No. It reads the
  existing snapshot fields only (FR-015).
- **Could it expose or overwrite credentials?** No. Pages read only
  `cached_data.json`. The data island contains only public leaderboard fields,
  escaped by `tojson`.
- **Does it add a web-request dependency on Strava?** No. The connect action links
  to the existing `/authorize` route; pages make no Strava calls (FR-013). Tests
  assert it.
- **Migration, backward compatibility, rollback?** No data migration. Old and new
  templates read the same snapshot. Rollback is a revert. The risk is deployment
  packaging: missing `static/` in the zip. It is mitigated by a task and a
  post-deploy check.
- **Which scenarios prove the outcome?** Unit and route tests cover US1 1/3/4, US3,
  US4 4, US5 1/3, FR-013/014 and SC-004/005/007. Browser checks in `quickstart.md`
  cover US1 2, US2, US4 1–3/5, US5 2 and SC-001/002/003/006.

## Testing strategy

- **`leaderboard_view.py` unit tests** in `test_app.py`: totals match sums (SC-004);
  initials for accents, single names and non-letters; bar percentages and minimum;
  missing elevation; 0, 1, 2 and 3+ athletes; ties keep order; freshness at
  2h59m, exactly 3h and 3h01m (SC-007), `N/A` and unparseable strings; recent
  winners across January, missing and nameless months.
- **Route tests** with `load_cached_data` patched: `/` contains the podium, rows,
  totals, Spanish copy, the stale warning when due, and a data island that escapes
  a `</script>` name; the empty snapshot renders the empty state and `N/A`; `/` and
  `/athlete_of_the_month` both use the shared navigation; the monthly page still
  shows 12 months and `Aún no hay ganador`; `requests.post` and blob writes are
  never called (SC-005).
- **Contrast test:** parse the light and dark token values from `static/css/app.css`
  and assert every documented text/background pair is at least 4.5:1, and 3:1 for
  large text and non-text UI (SC-002). Pure Python, no dependency.
- **Packaging test:** assert every file referenced from templates under `static/`
  exists and that the deploy workflow's zip step lists `static` and
  `leaderboard_view.py`.
- **Browser verification (`quickstart.md`):** manual checklist at 320, 360, 390,
  768, 1440 and 2560 px; light and dark; toggle persistence; keyboard-only use;
  screen reader labels; metric switch and search with 100 generated athletes
  (SC-003); share with and without a native share sheet; JavaScript disabled.

## Deployment and rollback

The web app deploys on push to `main`. After the deploy, open `/` and
`/athlete_of_the_month` on the live site: confirm the stylesheet, script and images
load (no 404s) in both themes, and the stale indicator is correct for the current
snapshot. Rollback: revert the feature commits and push; no data changes to undo.
