# Implementation Plan: Strava profile photos

**Spec:** `specs/003-strava-profile-photos/spec.md`
**Sibling plan:** `bicipasieros-function/specs/006-publish-profile-photos/plan.md`

## Technical context

- Builds on spec 002: avatars are rendered by one Jinja macro (initials underneath,
  an `<img>` on top that removes itself on error), and `app.js` fills cloned
  templates from the JSON data island.
- The Function will add optional `athlete_id` and `photo_url` to each
  `cached_data.json` row, and `photo_url` to monthly winner entries. Until it
  deploys, the fields are absent.
- The monthly page renders its own `<img>` with a logo fallback today, outside the
  avatar macro.

## Design

### View model (`leaderboard_view.py`)

- New `strava_photo_url(value)`: returns the value only for a string starting with
  `https://`, else `None` (FR-002). The Function already filters placeholders; the
  web app re-checks the scheme because it renders what it reads.
- Each athlete gains `strava_photo_url` alongside the existing storage `photo_url`.
  `recent_winners` entries gain `strava_photo_url` from the winner entry.
- A snapshot without the fields yields `strava_photo_url=None` everywhere
  (FR-005).

### One avatar, three sources (FR-001, FR-003)

The avatar `<img>` starts with the best available source and steps down on error:

```html
<img src="{{ strava or storage }}" data-fallback="{{ storage if strava else '' }}"
     alt="" loading="lazy" referrerpolicy="no-referrer"
     onerror="if (this.dataset.fallback) { this.src = this.dataset.fallback; this.dataset.fallback = ''; } else { this.remove(); }">
```

Initials stay underneath, so a removed image reveals them and no broken icon is
ever shown. Only one image request is made when the Strava photo loads.
`referrerpolicy="no-referrer"` stops the page URL leaking to Strava's CDN.
`app.js` sets `src` and `data-fallback` the same way when it clones templates.

### Shared macro and the monthly page (FR-007)

Move the `avatar` macro from `index.html` into `templates/_macros.html`, imported by
both pages. The monthly page's winner `<img>` and its logo fallback are replaced by
the avatar macro at 112 px with the gold ring. `athlete_of_the_month.py` adds
`initials`, `tone`, `photo_url` and `strava_photo_url` for each winner, reusing the
`leaderboard_view` helpers. This changes baseline US3 scenario 3 (logo fallback)
to the shared chain; `AGENTS.md` §4 is updated with it.

### Consent notice (FR-004)

The text becomes: "Al conectar, tu nombre, tu foto de perfil y tus totales
aparecerán públicamente en este ranking."

## Constitution checks (AGENTS.md §7)

- **Does this affect the Function App or a blob contract?** Yes: additive
  `cached_data.json` fields, specified in Function spec 006 and documented
  identically in both `AGENTS.md` §5. **Deploy the Function first.** The web
  release is also safe on its own (FR-005).
- **Could it expose or overwrite credentials?** No. The web app reads only
  `cached_data.json`; photo URLs are public image links, not tokens.
- **Does it add a web-request dependency on Strava?** Not from the server. Browsers
  load images from Strava's CDN, like any hotlinked image; page requests still make
  zero Strava API calls (FR-006).
- **Migration, backward compatibility, rollback?** No migration. Old snapshots
  render as spec 002. Rollback is a revert of either side, in any order.
- **Which scenarios prove it?** US1 1–4 and US3 1 by view-model and route tests;
  the load-failure chain by a browser check.

## Testing strategy

- **Unit (`test_app.py`):** `strava_photo_url` for https, http, relative, empty,
  None and non-strings; athletes and recent winners carry it; snapshots without it
  give `None`.
- **Route:** `/` renders the Strava URL as `src` with the storage URL as
  `data-fallback` and `referrerpolicy="no-referrer"`; without a Strava photo, the
  storage URL is `src` with an empty fallback; the data island carries
  `strava_photo_url`; the monthly page uses the avatar macro (initials present, no
  logo fallback) for winners with and without Strava photos; the consent text
  mentions the photo; zero Strava calls.
- **Browser (`quickstart.md`):** a preview snapshot with one valid Strava-style
  URL, one 404 URL with a storage photo, and one with neither. Confirm the photo,
  the storage photo and the initials respectively, with no broken icons, on both
  pages and after switching metrics.
