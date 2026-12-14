# Tasks: Monthly winners redesign

**Spec:** `specs/004-monthly-winners-redesign/spec.md` · **Plan:** `specs/004-monthly-winners-redesign/plan.md`

## Foundation

- [x] T001 Add `build_monthly` unit tests in test_app.py for January, September and December: order, in-progress month, upcoming text, featured month, and 12 months accounted for (FR-003, FR-004, FR-005). Confirm they fail first.
- [x] T002 Implement `build_monthly` in leaderboard_view.py and switch athlete_of_the_month.py to it, removing the old month loop.

## US1 — See both categories' winners (P1)

- [x] T003 [US1] Add unit tests in test_app.py for category entries: winner fields and formatting (km with 1 decimal, m with 0 decimals), photos through the spec 003 fields, and the same athlete winning different categories (FR-001, FR-002, SC-001).
- [x] T004 [US1] Add route tests in test_app.py: each completed month renders both categories, the switch has labelled buttons with `aria-pressed` and is hidden until JavaScript runs, and no Strava calls or blob writes happen, reading only existing snapshot fields (FR-008, FR-009, SC-003).
- [x] T005 [US1] Rewrite templates/athlete_of_the_month.html with the hero, switch, in-progress card, featured month, earlier months and upcoming line, rendering both categories per month with the shared `avatar` macro.
- [x] T006 [US1] Implement the category switch in static/js/app.js (`data-category-view`, `aria-pressed`, `aria-live` announcement) and the matching CSS in static/css/app.css.

## US2 — Understand each month's state (P1)

- [x] T007 [US2] Add unit and route tests in test_app.py for the `no_winner`, `no_activity` and `unavailable` states and their Spanish copy, the in-progress card, and a previous-year snapshot after New Year (FR-003, FR-007, SC-002).
- [x] T008 [US2] Implement the state copy and the in-progress and upcoming styles in templates/athlete_of_the_month.html and static/css/app.css.

## US3 — Scan the year quickly (P2)

- [x] T009 [US3] Style the phone list and the desktop featured card and 4-column grid from the mockup in static/css/app.css, removing the old `month-grid`/`month-card` rules (FR-006).
- [x] T010 [US3] Run the spec 002 contrast test unchanged and extend the page test to assert the new page uses only existing tokens (SC-004).

## Polish

- [x] T011 [P] Update AGENTS.md §4 (baseline US3 and SC-006) and §9 (elevation winners now shown), and README.md features.
- [x] T012 Write specs/004-monthly-winners-redesign/quickstart.md and run the browser checks with a local preview at 320, 390 and 1440 px, in both themes, with and without JavaScript; record the results.
- [x] T013 Run `python -m unittest test_app -v` and `git diff --check`, map every FR/SC to evidence below, deploy, and check the live page.

## Convergence evidence

- Test-first: the 12 `build_monthly` unit tests failed (28 errors, no function)
  before T002, and the new page tests failed (8 failures, 3 errors) before the
  template was rewritten; both then passed.
- US1 / FR-001, FR-002, FR-009 / SC-001: unit tests cover winner fields,
  formatting (km with 1 decimal, m with 0), photos and one athlete winning both
  categories in different months. Page tests show both categories in all 8
  completed months, and a labelled switch with `aria-pressed` that is hidden until
  JavaScript runs. In the browser, the switch changes every month to its elevation
  winner and announces the change (quickstart 2).
- US2 / FR-003–005, FR-007 / SC-002: unit tests cover January, September and
  December, Panama time at a UTC month boundary, all four category states, a
  previous-year snapshot after New Year, and 12 months accounted for in every month
  of the year. Page tests cover the order, the in-progress card, the state copy,
  January (no switch, no featured month) and December (no upcoming line).
- US3 / FR-006 / SC-004: layout matches the approved mockup on phone and desktop;
  no horizontal scroll at 320 and 390 px; a new test shows the monthly styles use
  theme tokens only, so the existing contrast tests cover them.
- FR-008 / SC-003: page tests assert zero Strava calls and blob writes; only
  existing snapshot fields are read.
- The spec 002/003 monthly-page tests were updated from the old 12-card grid to the
  new structure. Their photo-chain assertions are unchanged.
- Known limitation, recorded in quickstart.md: without JavaScript, a failing photo
  shows a broken-image icon.
- `python -m unittest test_app`: Ran 111 tests pass (local Python 3.14); `git diff
  --check` passes.
- T013 deploy: commit 3c6b904, run 36661781895 (111 tests in CI). On the live site,
  `/athlete_of_the_month` showed Septiembre as "En curso", the featured August
  winners in both categories, 7 earlier months with both categories each, the
  upcoming line and 16 loading Strava photos. The operator checked the live page
  and confirmed it.
