# Tasks: Strava profile photos

**Spec:** `specs/003-strava-profile-photos/spec.md` · **Plan:** `specs/003-strava-profile-photos/plan.md`

## Foundation

- [x] T001 Complete ../bicipasieros-function/specs/006-publish-profile-photos/tasks.md T001–T007 so the snapshot contract exists and is tested before the web change.
- [x] T002 Move the `avatar` macro from templates/index.html into templates/_macros.html and import it in templates/index.html; confirm the existing tests still pass.

## US1 — See each athlete's Strava photo (P1)

- [x] T003 [US1] Add unit tests in test_app.py for `strava_photo_url`, athletes and recent winners carrying it, and snapshots without photo fields (FR-002, FR-005).
- [x] T004 [US1] Implement `strava_photo_url` and the new fields in leaderboard_view.py.
- [x] T005 [US1] Add route tests in test_app.py for the avatar `src`, `data-fallback`, `referrerpolicy`, the data island field, and zero Strava calls (FR-001, FR-003, FR-006, SC-001, SC-003).
- [x] T006 [US1] Implement the three-source avatar in templates/_macros.html and the matching `src`/`data-fallback` handling in static/js/app.js.
- [x] T007 [US1] Add route tests in test_app.py for the monthly page using the avatar macro, with and without Strava photos, and no logo fallback (FR-007).
- [x] T008 [US1] Switch templates/athlete_of_the_month.html to the avatar macro and add the winner fields in athlete_of_the_month.py; style the 112 px winner avatar in static/css/app.css.

## US2 — Keep photos current (P2)

- [x] T009 [US2] Verified by the Function's spec 006 T006 (daily refresh); no web change. Record the cross-reference in the evidence below (FR-009).

## US3 — Consent covers the photo (P1)

- [x] T010 [US3] Update the consent notice in templates/index.html and its route test in test_app.py (FR-004).

## Polish

- [x] T011 [P] Update AGENTS.md §4 (baseline US3 scenario 3 now uses the shared avatar chain) and §5 (new snapshot fields, identical to the Function), and README.md avatar description (FR-008).
- [x] T012 Write specs/003-strava-profile-photos/quickstart.md, run the browser checks with a local preview (valid, failing and missing Strava photos on both pages, after metric switches), and record results (SC-002).
- [x] T013 Run `python -m unittest test_app -v` and `git diff --check`, map FR/SC to evidence below, deploy the Function before the web app, and check the live pages after both deploys.

## Convergence evidence

- T001: bicipasieros-function spec 006 is implemented and tested (63 tests); see
  its tasks.md evidence.
- US1 / FR-001–003, FR-005–007 / SC-001, SC-003: unit tests accept only https
  photo URLs and give `None` for snapshots without the fields; route tests show the
  Strava photo as `src` with the storage photo as `data-fallback` and
  `referrerpolicy="no-referrer"`, the storage photo with an empty fallback when
  there is no Strava photo, the data island field, the sidebar photo, and the
  monthly page using the shared avatar (initials present, no logo fallback). The
  spec 002 page tests also run again against photo snapshots (`StravaPhotoPageTests`
  inherits them), with zero Strava calls or blob writes.
- US2 / FR-009: covered by the Function's daily refresh tests (spec 006 T006).
- US3 / FR-004: the consent notice now reads "tu nombre, tu foto de perfil y tus
  totales"; route test updated.
- SC-002: browser checks in quickstart.md: Strava photo, fallback to storage photo,
  initials, no broken images on both pages, and after a metric switch.
- Implementation preceded the tests; the 7 new tests were run against the previous
  code and failed (3 failures, 9 errors), then passed.
- FR-008: the "Profile photos" paragraph in AGENTS.md §5 matches the Function's
  (checked with `diff`); §4 baseline US3 scenario 3 updated; README updated.
- 78 tests pass (local Python 3.14; CI 3.12). `git diff --check` passes.
- T013 deploy: Function commit 739b7a1 (run 36654895939, 63 tests) deployed first;
  this app's commit 8080203 (run 36655043558, 78 tests, package included
  templates/_macros.html) second. The 9:00 p.m. Panama run (02:00 UTC) published
  photos: all 14 live athletes carry a Strava photo URL, and all 14 load (hosted on
  Strava's CDN and, for some athletes, Google). The operator confirmed the photos
  look right on the live site.
