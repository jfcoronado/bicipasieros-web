# Feature Specification: Local logo, no storage photos

**Feature:** `007-local-logo-no-storage-photos`
**Status:** Implemented
**Created:** 2026-09-30

## Intent

The app hard-codes one storage address for two things: the community logo and
backup athlete photos found by display name (`images/<name>.jpg`, baseline FR-011).
Since spec 003, every live athlete has a Strava photo, which takes priority, so the
backup photos rarely show. Meanwhile the name-to-filename rule breaks on renames,
duplicate names and file renames, and every page depends on the storage account
for its logo. The operator chose (2026-09-30, `AGENTS.md` §9) to stop using the
storage photos and to serve the logo from the app itself. This resolves the §9
question about the hard-coded image address. No shared contract changes.

## User scenarios and testing

### US1 — Avatars without storage photos (P1)

As a community member, I want each avatar to show the athlete's Strava photo or
their initials, never a broken or mismatched picture.

**Why this priority:** It removes the fragile name-based lookup that could show the
wrong person's photo or produce extra failed requests.

**Independent test:** Render both pages from snapshots with and without
`photo_url`, and check which images are requested.

1. Given an athlete or winner with a published Strava photo, then the avatar shows
   it, on the leaderboard, sidebar and monthly page, including after a metric or
   category switch.
2. Given no published Strava photo, then the avatar shows colored initials and
   requests no image.
3. Given a Strava photo that fails to load, then the avatar shows colored initials
   with no broken-image icon (JavaScript enabled).
4. No page requests an image from the storage account.

### US2 — Logo served by the app (P1)

As a visitor, I want the logo and app icon to load from the site itself, so that
they appear quickly and do not depend on another service.

**Why this priority:** Removes the last runtime dependency on the storage account's
public images.

**Independent test:** Render pages and the manifest and check every logo reference.

1. Given any page, then the header logo and home-screen icon load from the app.
2. Given `/manifest.json`, then its icon is the app's own logo with its real size
   and type.
3. Given a deploy, then the logo file is part of the package.

### Edge cases

- Athletes whose storage photo existed but whose Strava photo is missing: they now
  show initials (accepted by the operator).
- Snapshots from before spec 003 (no `photo_url`): initials for everyone.
- The logo is not square (279×227): shown as today, not stretched.

## Requirements

- **FR-001** Avatars MUST use the published Strava photo, else colored initials;
  the community storage account MUST NOT be used for athlete photos.
- **FR-002** A failed Strava photo MUST reveal the initials without a broken-image
  icon when JavaScript runs.
- **FR-003** The logo MUST be served from the app's static files on every page and
  in the manifest, with its real dimensions declared.
- **FR-004** No page or manifest MUST reference the storage account's image URLs.
- **FR-005** Baseline FR-011 (image filename rule), US3 scenario 4, the shared
  "Profile photos" fallback text and the §4 image assumption MUST be updated in both
  `AGENTS.md` files; the §9 question MUST be marked resolved.

## Success criteria

- **SC-001** Zero requests to the storage account's `images/` path from any page.
- **SC-002** Every avatar shows either a Strava photo or initials; zero broken
  images on both pages.
- **SC-003** Pages still make zero Strava API calls and zero storage writes.

## Clarifications

### Session 2026-09-30 (operator)

- Option C chosen: stop using storage photos and move the logo into the app.
- Accepted cost: athletes with a storage photo but no Strava photo show initials.
