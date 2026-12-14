# Tasks

- [x] T001 [US1] View-model tests for state by Panama date, totals, theme and challenge choice, and structure checks in test_app.py
- [x] T002 [US1] `check_challenges`, `build_challenge`, `current_challenge` in leaderboard_view.py
- [x] T003 [US1] `/reto` route in app.py and templates/challenge.html, with page tests
- [x] T004 [US2] Banner in templates/index.html, menu links in templates/base.html, monthly page link, with page tests
- [x] T005 [US3] Christmas tokens and styles in static/css/app.css, with token and contrast tests
- [x] T006 Update AGENTS.md and README.md

## Convergence evidence

- Full suite: 181 tests pass (`python -m unittest test_app`).
- Rendered `/reto` (running, upcoming, finished) and `/` at 390 px and 1280 px in
  light and dark themes; no horizontal scroll.
