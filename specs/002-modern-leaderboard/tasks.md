# Tasks: Modern leaderboard redesign

**Spec:** `specs/002-modern-leaderboard/spec.md` · **Plan:** `specs/002-modern-leaderboard/plan.md`

## Setup

- [x] T001 Research Strava's API brand guidelines for the connect button and attribution; save the official assets in static/img/ and record the rules that apply in specs/002-modern-leaderboard/research.md.
- [x] T002 Add `static` and `leaderboard_view.py` to the zip step in .github/workflows/main_bicipasieros.yml, plus a packaging test in test_app.py that checks the workflow lists them.

## Foundation (blocks all stories)

- [x] T003 [P] Create static/css/app.css with the mockup's light and dark design tokens (`:root`, `prefers-color-scheme`, `[data-theme]`), type scale, spacing, and the phone/desktop breakpoints.
- [x] T004 [P] Create leaderboard_view.py with `build_leaderboard(snapshot, now)`, the shared athlete image-URL helper, and the Panama number-format function; switch athlete_of_the_month.py to the shared image helper.
- [x] T005 Create templates/base.html (head, fonts, stylesheet, inline theme bootstrap, header with logo, desktop top bar, mobile bottom tab bar, content block) (FR-009) and register the number-format Jinja filter in app.py.
- [x] T006 Add view-model unit tests in test_app.py: totals, initials, bar percentages, missing elevation, 0–3+ athletes, tie order, image URLs (SC-004).

## US1 — Read the ranking comfortably on a phone (P1)

- [x] T007 [US1] Add route tests in test_app.py: `/` renders podium and rows from a fixed snapshot, handles 1–2 athletes, renders the empty state with `N/A`, and makes no Strava call or blob write (US1 1/3/4, FR-013, SC-005).
- [x] T008 [US1] Rewrite templates/index.html to extend base.html with the server-rendered podium and rows, and pass the view model from `home()` in app.py (FR-001, FR-003, FR-014).
- [x] T009 [US1] Style the podium, rows, avatars (photo over initials) and bars for phone and desktop in static/css/app.css; confirm no horizontal scroll at 320–2560 px (quickstart) (FR-001, FR-002, FR-008b).

## US2 — Compare by distance or elevation, and find an athlete (P1)

- [x] T010 [US2] Add a route test in test_app.py that the JSON data island escapes a `</script>` name and that search and metric controls have labels and `aria-pressed`.
- [x] T011 [US2] Add the data island, `<template>` elements, metric switch and search input to templates/index.html.
- [x] T012 [US2] Implement metric switch, accent-insensitive search, re-ranking, bars and the `aria-live` result count in static/js/app.js using `textContent` only (FR-004, FR-005).

## US3 — See community totals and freshness at a glance (P2)

- [x] T013 [US3] Add freshness unit tests in test_app.py at 2h59m, 3h and 3h01m, plus `N/A` and unparseable times, and a route test for the "Datos con retraso" text (SC-007).
- [x] T014 [US3] Implement freshness in leaderboard_view.py and render the totals strip and freshness line, with the stale state, in templates/index.html and static/css/app.css (FR-006, FR-007, FR-008a).

## US4 — Use the app in light or dark mode with consistent navigation (P2)

- [x] T015 [US4] Add a contrast test in test_app.py that parses both themes' tokens from static/css/app.css and checks every text/background pair (SC-002).
- [x] T016 [US4] Implement the theme toggle with remembered choice and storage-failure fallback in static/js/app.js and templates/base.html (FR-008).
- [x] T017 [US4] Convert templates/athlete_of_the_month.html to extend base.html with shared styles while keeping its 12 cards, winner content and logo fallback; add route tests in test_app.py for shared navigation on both pages and the unchanged monthly content (US4 4, SC-006).

## US5 — Join and share from the leaderboard (P3)

- [x] T018 [US5] Add unit tests in test_app.py for `recent_winners` (January, missing and nameless months) and route tests for the official connect button linking to `/authorize`, the consent notice beside it, the Powered by Strava footer, and the desktop sidebar.
- [x] T019 [US5] Add the connect section with the official button and consent notice, the Powered by Strava footer, the desktop sidebar and the share action to templates/index.html and templates/base.html, using T001's assets and rules (FR-010, FR-010a, FR-010b, US5 1–2/4).
- [x] T020 [US5] Implement native share with the WhatsApp fallback in static/js/app.js, and keep pull-to-refresh working (FR-011, FR-012).

## Polish

- [x] T021 [P] Update the manifest colors in app.py, and update README.md (features, static files) and AGENTS.md (architecture table, new files, §9 freshness question resolved at 3 hours).
- [x] T022 Write specs/002-modern-leaderboard/quickstart.md with the browser checklist from the plan; run it locally with a fixed snapshot and record the results.
- [x] T023 Run `python -m unittest test_app -v` and `git diff --check`, confirm no secrets in the diff, map every FR/SC to evidence below, and after deploying, check the live pages for 404s in both themes.

## Convergence evidence

- US1 / FR-001–003, FR-014 / SC-005: route tests render the podium and rows on the
  server for 1, 2, 3 and 5 athletes and the empty state with `N/A`, with no Strava
  call or cache write. Browser: phone and desktop layouts match the mockup
  (quickstart 2–4); no horizontal scroll at 320 and 390 px after fixing the double
  Strava button (quickstart 1).
- US2 / FR-004, FR-005 / SC-003: browser checks of metric switch, accent-insensitive
  search, real positions, no-results and restore (quickstart 5–6); 100 athletes
  re-render in at most 27 ms on a laptop (not measured on a phone). The data island
  test proves a `</script>` name cannot break out.
- US3 / FR-006–007, FR-008a / SC-004, SC-007: unit tests compare totals with sums
  and check freshness at 2h59m, 3h and 3h01m, relative text, Spanish labels, UTC to
  Panama, and unparseable values; route tests show fresh and stale states.
- US4 / FR-008, FR-009 / SC-002, SC-006: contrast tests pass for 19 text pairs and 3
  state pairs in both themes; they also check that both dark blocks match. Two light-theme fixes came from
  this: the metric switch track became white (orange on beige was 2.77:1) and the
  focus ring uses the darker orange. Toggle persistence and labels checked in the
  browser; both pages share navigation (route tests, quickstart 9).
- US5 / FR-010, FR-010a, FR-010b, FR-011, FR-012: route tests check the official
  button links to `/authorize`, the consent notice, the Powered by Strava footer,
  the sidebar winners and the WhatsApp fallback. Native share and pull-to-refresh
  need a real phone (quickstart 13).
- FR-013 / FR-015: pages only read `cached_data.json`; no contract change.
- T001 finding: Strava API Agreement §2.3 (consent) led to clarification Q5 and
  FR-010a.
- `python -m unittest test_app`: Ran 58 tests, all passing (local Python 3.14).
  `git diff --check` passes; no secrets in the diff (test settings are placeholders).
- T023 post-deploy (run 36653231952, commit 4af5a32): CI ran 58 tests OK; the
  package included static/ and leaderboard_view.py; on
  https://bicipasieros.azurewebsites.net, `/`, `/athlete_of_the_month`, the CSS, JS,
  Strava images and manifest returned 200 and the live ranking rendered with a fresh
  timestamp. The operator reviewed the live site; missing photos were expected (only
  3 of 14 athletes have storage photos) and led to spec 003.
- 2026-09-30: the operator tested the live site on their phone after spec 003 and
  reported it works well (quickstart items 13–14).
