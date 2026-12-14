# Tasks: Visible cache failures

**Spec:** `specs/006-cache-integrity/spec.md` · **Plan:** `specs/006-cache-integrity/plan.md`

## Foundation

- [x] T001 Add tests in test_app.py for `load_cached_data`: missing blob keeps the empty structure; storage errors and invalid JSON raise `CacheUnavailable` with the right kind (FR-001). Confirm they fail first.
- [x] T002 Add `CacheUnavailable` to leaderboard_view.py and raise it from `load_cached_data` in utils.py.
- [x] T003 Add unit tests in test_app.py for `check_ranking` and `check_monthly` covering every edge case in the spec and valid snapshots. Confirm they fail first.
- [x] T004 Implement `check_ranking` and `check_monthly` in leaderboard_view.py.

## US1 — Honest message when the ranking can't be read (P1)

- [x] T005 [US1] Add route tests in test_app.py: each probed failure gives 503 on both pages with the Spanish message, shared navigation, no athlete data and no "Aún no hay datos"; a missing cache and an empty `data` list keep the empty state; zero Strava calls or writes (FR-002, FR-005, SC-001, SC-003). Confirm they fail first.
- [x] T006 [US1] Add templates/unavailable.html, the `CacheUnavailable` error handler in app.py, and call the checks from `home()` and `athlete_of_month()`, removing the old non-object fallback.

## US2 — Operators can tell what went wrong (P1)

- [x] T007 [US2] Add log assertions in test_app.py: exactly one ERROR per failing request naming the kind, and no cache contents (FR-003, SC-002). Confirm and fix any gaps in app.py.

## US3 — A secondary problem doesn't take the page down (P2)

- [x] T008 [US3] Add route tests in test_app.py: malformed winner maps give a 200 leaderboard with the ranking and the unavailable-winners sidebar, and a 503 monthly page; one malformed row makes the ranking unavailable (FR-004). Confirm they fail first.
- [x] T009 [US3] Implement the sidebar fallback in app.py and templates/index.html.

## Polish

- [x] T010 [P] Update AGENTS.md (baseline FR-009 clarified, §9 cache item removed, architecture table) and README.md (FR-006).
- [x] T011 Run `python -m unittest test_app -v` and `git diff --check`, record evidence below, deploy, and confirm the live pages still render normally.

## Convergence evidence

- Before/after probe on both pages:

  | Cache content | `/` before | `/` after | monthly before | monthly after |
  | --- | --- | --- | --- | --- |
  | Valid JSON list | 200 "no data yet" | 503 | 200 | 503 |
  | `data` is an object | 200 blank podium | 503 | 200 | 503 |
  | Row not an object / no name | 200 blank entries | 503 | 200 | 503 |
  | `monthly_leaders` is a list | 500 crash | 200, sidebar unavailable | 200 | 503 |
  | Invalid JSON / storage | 500 Flask English page | 503 Spanish page | 500 | 503 |

- Test-first: T001 (3 errors), T003 (20 errors), T005 (every probed case) and T008
  (the crash, plus the missing log) failed before their implementations. T007's
  log assertion passed on first run because T006's handler already logged
  correctly; it is recorded as an acceptance check.
- US1 / FR-001, FR-002, FR-005 / SC-001, SC-003: every probed failure gives 503
  on both pages with the Spanish message, shared layout and no athlete data or
  "no data yet" text. A missing cache and an empty or absent `data` keep the empty
  state. There are no Strava calls or writes.
- US2 / FR-003 / SC-002: exactly one ERROR per failing request, "Leaderboard cache
  unavailable: <kind>", with no cache contents.
- US3 / FR-004: malformed winner maps keep a 200 leaderboard with the ranking and
  "Los ganadores del mes no están disponibles en este momento." in the sidebar,
  and the monthly page is 503. A single malformed row makes the ranking
  unavailable.
- Absent fields keep their documented defaults (older snapshots without photos or
  elevation winners are unaffected; all spec 002–005 tests pass unchanged).
- FR-006: AGENTS.md baseline FR-009 clarified, §9 item removed, architecture table
  updated; README updated.
- 143 tests pass (local Python 3.14; CI 3.12). `git diff --check` passes.
- T011: commit 1ace7e2 deployed (CI green, 03:23 UTC). 2026-09-30 13:39 UTC live check: the 8:00 a.m. Panama snapshot (published after the Function deploy at 03:12 UTC) renders 14 athletes ranked 1–14 in descending distance, all with photos; no real ties exist yet, so shared ranks are not visible live. `/athlete_of_the_month` renders the spec 004 structure with the category switch.
  The 503 unavailable page was not triggered in production, because that needs corrupt
  cache data; it is covered by the route tests.
