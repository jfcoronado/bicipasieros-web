# Implementation Plan: Visible cache failures

**Spec:** `specs/006-cache-integrity/spec.md`

## Technical context

- `utils.load_cached_data` returns an empty structure when the blob is missing,
  and otherwise returns `json.loads` of the blob; any storage or JSON error
  propagates as a raw exception (Flask's default 500 page).
- `home()` replaces a non-object root with an empty structure (the "no data yet"
  bug). `build_leaderboard` and `build_monthly` are deliberately tolerant of bad
  types, which is how garbage becomes blank rows.
- `recent_winners` calls `.get` on `monthly_leaders`, which crashes when it is not
  an object.

## Design

### One exception, raised at the edges

`leaderboard_view.CacheUnavailable(kind)` carries a fixed, content-free
description, such as `"storage unavailable"`, `"invalid JSON"`,
`"invalid structure: data[3].distance"` or `"invalid structure: monthly_leaders"`.
It lives in `leaderboard_view.py` so both the view model and `utils.py` can use it
without a new module.

- `utils.load_cached_data`: a missing blob still returns the empty structure
  (FR-001). Any exception from `exists`/`download_blob` becomes
  `CacheUnavailable("storage unavailable")`, and a JSON decode error becomes
  `CacheUnavailable("invalid JSON")`. The original exception is chained for
  debugging but never logged with contents.
- `leaderboard_view.check_ranking(snapshot)` raises
  `CacheUnavailable("invalid structure: …")` when the root is not an object, when
  `data` is present but not a list, or for any row that isn't an object, lacks a
  non-empty string `name`, or has a non-numeric (or boolean) `activities`,
  `distance` or `elevation`, or a non-integer `rank`. It returns nothing when valid.
  Missing `data` counts as an empty ranking, as today.
- `leaderboard_view.check_monthly(snapshot)` returns `None` when valid, otherwise
  the failure kind. Each winner map, if present, must be an object whose values are
  objects with a string or null `name`. A missing map stays valid: spec 004 shows it
  as "Categoría no disponible".

`build_leaderboard` and `build_monthly` stay tolerant and unchanged; the checks run
in the routes before them. This keeps spec 002/004 behavior and tests intact.

### Routes

- `home()`: load, then `check_ranking`, then `monthly_problem = check_monthly(...)`.
  If there's a monthly problem, log it and build with the winner maps removed, and
  the sidebar shows "Los ganadores del mes no están disponibles en este momento."
  (FR-004). The old non-object fallback is removed.
- `athlete_of_month()`: load, then `check_ranking`, then `check_monthly`; any
  problem raises `CacheUnavailable`.
- `app.errorhandler(CacheUnavailable)`: logs
  `"Leaderboard cache unavailable: %s"` with the kind at ERROR, once per request
  (FR-003), and renders `templates/unavailable.html` with status 503 (FR-002,
  FR-005). Blueprint routes are covered by the app-level handler.

### Unavailable page

`templates/unavailable.html` extends `base.html` (navigation, theme, footer). It has
a hero with "Ranking Bicipasieros", the message "El ranking no está disponible en
este momento. Vuelve a intentarlo en unos minutos.", and a "Reintentar" link to the
current page. It shows no athlete data.

## Constitution checks (AGENTS.md §7)

- **Does this affect the Function App or a blob contract?** No; it reads the same
  fields and makes the existing contract strict at the web edge.
- **Could it expose or overwrite credentials?** No; logs carry fixed kinds only,
  never blob contents.
- **Does it add a web-request dependency on Strava?** No.
- **Migration, backward compatibility, rollback?** Valid snapshots (including ones
  without photo or elevation fields) render exactly as before. Rollback is a revert.
- **Which scenarios prove it?** Route tests for every probed case on both pages,
  log assertions, and the unchanged spec 002–005 suites.

## Testing strategy

- `load_cached_data` with a fake blob client: missing blob gives the empty
  structure; `exists` or `download_blob` raising gives "storage unavailable";
  invalid JSON gives "invalid JSON".
- `check_ranking` and `check_monthly` unit tests for each edge case in the spec,
  plus valid snapshots (including an empty `data` list, and no elevation map).
- Route tests for every probed case: 503, the Spanish message, the shared
  navigation, no athlete names, no "Aún no hay datos", exactly one ERROR log naming
  the kind and containing no cache contents, and zero Strava calls or writes.
  Malformed monthly maps give a 200 leaderboard with the unavailable-winners
  sidebar, and a 503 monthly page.
- The contrast and packaging tests still pass (the new template uses existing
  classes and tokens).
