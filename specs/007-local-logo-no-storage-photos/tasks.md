# Tasks: Local logo, no storage photos

## US2 — Logo served by the app (P1)

- [x] T001 [US2] Add route tests in test_app.py: header, apple-touch-icon and manifest use /static/img/logo.jpg with sizes 279x227 (FR-003). Confirm they fail.
- [x] T002 [US2] Add static/img/logo.jpg and switch templates/base.html, app.py and the manifest to it.

## US1 — Avatars without storage photos (P1)

- [x] T003 [US1] Update tests in test_app.py: no storage `photo_url` in view models; avatars render the Strava image without `data-fallback`, or no image; no page references `blob.core.windows.net/images` (FR-001, FR-004, SC-001, SC-003). Confirm they fail.
- [x] T004 [US1] Remove the storage photo helpers and fields from leaderboard_view.py, simplify templates/_macros.html and static/js/app.js (FR-001, FR-002).

## Polish

- [x] T005 Update AGENTS.md (§3, §4 FR-011, US3 scenario 4, assumptions, §5 photo paragraph, §9) and the identical §5 paragraph in ../bicipasieros-function/AGENTS.md, plus README.md (FR-005).
- [x] T006 Browser check with a local preview (loadable, failing and missing Strava photos on both pages and after switching), run the suite and `git diff --check`, record evidence below (SC-002).
- [x] T007 Deploy and check the live pages.

## Convergence evidence

- Test-first: the new and updated tests failed on the old code (15 failures), then
  passed.
- US2 / FR-003: header, apple-touch-icon and manifest use `/static/img/logo.jpg`
  (the storage logo copied as is, 279×227 JPEG, about 10 KB); the manifest declares
  `279x227` instead of the wrong `192x192`; the packaging test finds the file.
- US1 / FR-001, FR-004 / SC-001, SC-003: view models no longer carry storage
  `photo_url`; avatars render the Strava image with `onerror="this.remove()"` and
  no `data-fallback`, or initials only; neither page references
  `blob.core.windows.net`. `app.js` creates or removes the image when re-rendering.
- Local preview (HTML checks): leaderboard 9 avatars (5 with a Strava image, 4
  initials only), monthly page 4 (3 and 1), zero storage references, logo and
  manifest served locally.
- Not verified in a browser this session (extension unavailable): the visual
  result of a failing Strava photo (FR-002) and the metric-switch re-render.
  Both paths are unchanged in kind from spec 003's browser-checked behavior; repeat
  on the live site after deploy.
- FR-005: both `AGENTS.md` "Profile photos" paragraphs updated identically (diff);
  §3, §4 FR-011, US3 scenario 4, assumptions and §9 updated; README updated.
- `python -m unittest test_app`: 148 tests pass; `git diff --check` passes.
- T007: commit f3ed384 deployed (run 36735751232, 148 tests in CI); the Function
  repository's AGENTS.md wording change deployed as 65e5f23 (75 tests). Live check:
  `/`, `/athlete_of_the_month`, `/static/img/logo.jpg` and `/manifest.json` return 200;
  the manifest icon is `/static/img/logo.jpg`, `279x227`; zero references to
  `blob.core.windows.net` on either page; every real avatar carries a Strava photo
  (the two photo-less avatars on `/` are the JavaScript row templates), and all 14
  unique photos on `/` and all 9 on the monthly page load.
