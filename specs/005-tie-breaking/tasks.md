# Tasks: Tie-breaking rule

**Spec:** `specs/005-tie-breaking/spec.md` · **Plan:** `specs/005-tie-breaking/plan.md`

## Foundation

- [x] T001 Add unit tests in test_app.py for half-up `format_number` (5234.65, 0.05, 48210.5, existing cases) and for `athlete_id` in athletes; confirm they fail first (FR-005).
- [x] T002 Switch `format_number` in leaderboard_view.py to `Decimal` with `ROUND_HALF_UP` and add `athlete_id` to `_athlete`.

## US1 — Equal totals are ranked fairly and predictably (P1)

- [x] T003 [US1] Add route tests in test_app.py for published ranks 1,1,3 (two "1.er lugar", slots 1–2, bronze in slot 3), 1,2,2,4, and 1,2,3,3 (second 3 heads the list); old sequential snapshots unchanged. Confirm they fail first (US1 3, FR-002, FR-007, FR-008).
- [x] T004 [US1] Split podium slot and rank classes in templates/index.html (`podium__slot--N`, `podium__item--rank-N`), update static/css/app.css, and look up the place label by rank.
- [x] T005 [US1] Complete ../bicipasieros-function/specs/007-tie-breaking/tasks.md T001–T006 (published order, shared ranks, monthly winners; FR-001, FR-004, SC-001).

## US2 — The Altimetría view uses the same rule (P1)

- [x] T006 [US2] In static/js/app.js, keep the published order and rank for Distancia; sort Altimetría by displayed elevation, displayed distance, folded name, then athlete ID, with shared positions; set podium slot and rank classes as the server does (FR-003, SC-002).
- [x] T007 [US2] Write specs/005-tie-breaking/quickstart.md and run the browser tie checks with a local preview fixture; record results.

## Polish

- [x] T008 [P] Update AGENTS.md §5 (the tie rule, identical to the Function; `rank` may repeat) and §9 (remove the tie-breaking item), and README.md (FR-006).
- [x] T009 Run `python -m unittest test_app -v` and `git diff --check`, and record evidence below (SC-003).
- [x] T010 Deploy this app first, then the Function; after the Function's next run, check the live ranking and record the result.

## Convergence evidence

- Test-first throughout. T001's rounding and `athlete_id` tests failed before T002
  (4 failures, 1 error): the server showed 5,234.65 as "5,234.6", 1.25 as "1.2" and
  48,210.5 as "48,210" while the browser showed "5,234.7", "1.3" and "48,211".
  T003's podium tests failed before T004 (3 failures); two passed already because
  labels were already looked up by rank, and they stay as guards.
- FR-005: `format_number` now rounds half-up from the decimal form, matching `Intl`.
  One spec 004 expectation changed accordingly (655.25 km now shows "655.3", as the
  browser always showed).
- US1 3 / FR-002, FR-007, FR-008: route tests for published ranks 1,1,3 / 1,2,2,4 /
  1,2,3,3 / 1,1,1,1 and old sequential snapshots. The podium slot comes from list
  position and the medal and label from rank. Planning note corrected during
  implementation: a rank above 3 can never reach the podium, because each listed
  athlete's rank is at most its position.
- US2 / FR-003 / SC-002: the Altimetría rule was run in Node against a tie fixture
  and checked in the browser (quickstart.md). Distancia passes the published order
  and rank through unchanged.
- T005 / FR-001, FR-004, SC-001: bicipasieros-function spec 007 is implemented (75
  tests); see its evidence.
- FR-006: the "Tie-breaking" paragraph in AGENTS.md §5 is identical in both
  repositories (checked with `diff`); the §9 items are removed from both.
- 131 tests pass (local Python 3.14; CI 3.12). `git diff --check` passes.
- T010: web commit 47465a5 and Function commit fa9c5cd deployed successfully (CI green).
  2026-09-30 13:39 UTC live check: the 8:00 a.m. Panama snapshot (published after the Function deploy at 03:12 UTC) renders 14 athletes ranked 1–14 in descending distance, all with photos; no real ties exist yet, so shared ranks are not visible live. `/athlete_of_the_month` renders the spec 004 structure with the category switch.
