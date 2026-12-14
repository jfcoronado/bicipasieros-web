# Implementation Plan: Local logo, no storage photos

## Design

- **Logo:** copy the current `images/logo.jpg` (279×227 JPEG, about 10 KB) into
  `static/img/logo.jpg`. `base.html` (header, apple-touch-icon) uses
  `url_for('static', filename='img/logo.jpg')`. The manifest icon becomes
  `/static/img/logo.jpg` with `"sizes": "279x227"` (it wrongly declared 192×192).
  Proper square install icons stay out of scope.
- **View model (`leaderboard_view.py`):** remove `ATHLETE_IMAGE_BASE_URL`,
  `COMMUNITY_LOGO_URL` and `athlete_image_url`, and the storage `photo_url` fields on
  athletes, recent winners and monthly entries. `strava_photo_url` stays as the only
  photo field.
- **Avatar macro (`templates/_macros.html`):** render the `<img>` only when
  `strava_photo_url` exists; `onerror="this.remove()"` reveals the initials.
  `referrerpolicy="no-referrer"` stays.
- **`app.js`:** when filling a cloned row, set `src` if there is a Strava photo,
  else remove the `<img>`; drop the `data-fallback` handling.
- **`app.py`:** the logo URL comes from `url_for` inside the context processor;
  the manifest uses the static path.

## Constitution checks

- **Does this affect the Function App or a blob contract?** No schema change. The
  shared "Profile photos" paragraph's reader-fallback wording changes in both
  `AGENTS.md` files (documentation only; the Function is unchanged).
- **Could it expose or overwrite credentials?** No.
- **Does it add a web-request dependency on Strava?** No; it removes a dependency on
  storage.
- **Migration, backward compatibility, rollback?** None; revert to restore storage
  photos. The storage images can stay where they are.
- **Which scenarios prove it?** Unit and route tests for US1 1–2, 4 and US2 1–3; a
  browser check for US1 3.

## Testing

- **Unit:** no `photo_url` storage field on athletes, winners or monthly entries;
  `strava_photo_url` unchanged.
- **Route:** avatars with a Strava photo render `<img src=strava>` without
  `data-fallback`; without one, no `<img>` inside the avatar; no page contains
  `blob.core.windows.net/images`; the header and apple-touch-icon use
  `/static/img/logo.jpg`; the manifest icon is `/static/img/logo.jpg`, `279x227`,
  `image/jpeg`; the packaging test finds the logo in `static/`.
- **Browser:** a local preview with a loadable, a failing and a missing Strava
  photo on both pages, and after switching.
