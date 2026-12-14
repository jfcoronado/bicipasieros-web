# Feature Specification: Strava profile photos

**Feature:** `003-strava-profile-photos`
**Status:** Implemented
**Created:** 2026-09-30
**Sibling:** `bicipasieros-function/specs/006-publish-profile-photos/` (publishes the data)

## Intent

After spec 002, avatars use a photo from the community's storage account
(`images/<name>.jpg`) and fall back to colored initials. On 2026-09-30 only 3 of
14 live athletes had such a file, so most of the ranking shows initials. Every
athlete already has a Strava profile picture, and Strava returns its URL when the
athlete authorizes. This feature shows that picture, which requires the
synchronization Function to publish it in `cached_data.json` (a coordinated
contract change).

Facts checked on 2026-09-30 (Strava docs): the authorization response includes a
summary athlete with `profile` (large) and `profile_medium` photo URLs; token
refresh responses do not include the athlete; the default read limit is 100
requests per 15 minutes and 1,000 per day.

## User scenarios and testing

### US1 — See each athlete's Strava photo (P1)

As a community member, I want to see athletes' real profile pictures in the
ranking so that I recognize people at a glance.

**Why this priority:** It is the whole value of the feature.

**Independent test:** Render `/` from a snapshot whose rows carry photo URLs, some
empty or default, and check which image each avatar requests.

1. Given a published Strava photo for an athlete, when a visitor opens `/`, then
   the athlete's podium, row and sidebar avatars show that photo.
2. Given no usable Strava photo, then the avatar shows the athlete's photo from
   the community storage account if it exists, and colored initials otherwise.
3. Given a Strava photo that fails to load in the browser, then the avatar falls
   back the same way, without a broken-image icon.
4. Given a snapshot published before this feature (no photo fields), then the
   page behaves exactly as spec 002.

### US2 — Keep photos current (P2)

As an athlete, I want my current Strava picture to appear after I change it.

**Why this priority:** Useful, but a slightly old photo is still better than
initials.

**Independent test:** In the Function repository, change a fake athlete's photo
upstream and run the batch; check the published URL.

1. Given an athlete changes their Strava photo, then the ranking shows the new
   photo within about one day (the Function refreshes photos once per day).

### US3 — Consent covers the photo (P1)

As an athlete joining the ranking, I want to know my profile picture will be
public, so that my consent is informed.

**Why this priority:** Strava API Agreement §2.3 (see spec 002 `research.md`).

**Independent test:** Render `/` and check the notice text next to the connect
button.

1. Given the connect section, then the consent notice states that the athlete's
   name, profile photo and totals appear publicly in the ranking.
2. Given athletes who authorized before this notice, then their photos are shown
   too; the operator informs the community and removes anyone who objects.

### Edge cases

- Strava's default placeholder picture for athletes without a photo.
- Empty, missing, non-HTTPS or malformed photo URLs in the snapshot.
- An athlete who revokes access: the published photo URL may stop working.
- Duplicate display names (photos must follow `athlete_id`, not the name).
- The monthly page, which shows only the storage photo today, with the community
  logo as fallback. This feature changes that fallback to the shared chain (baseline
  US3 scenario 3 is updated accordingly).

## Requirements

- **FR-001** Avatars MUST prefer the Strava photo published for that athlete.
- **FR-002** Only absolute `https://` photo URLs MUST be used; anything else is
  treated as no photo.
- **FR-003** When the Strava photo is missing, unusable or fails to load, the
  avatar MUST fall back to the storage photo, then to colored initials, with no
  broken image shown.
- **FR-004** The consent notice MUST mention the profile photo.
- **FR-005** Snapshots without photo fields MUST render as in spec 002 (backward
  compatible).
- **FR-006** Photo URLs MUST come only from `cached_data.json`; pages make no
  Strava calls (baseline FR-008).
- **FR-007** The monthly winners page and the desktop sidebar MUST use the Strava
  photo published for each monthly winner, with the same fallback as the
  leaderboard.
- **FR-009** Photos MUST reflect a changed Strava picture within one day.
- **FR-008** Both repositories' `AGENTS.md` §5 MUST document the new snapshot
  fields identically.

## Success criteria

- **SC-001** Every athlete with a real Strava photo shows it on the next page load
  after the Function publishes it.
- **SC-002** Zero broken-image icons on `/` and `/athlete_of_the_month`.
- **SC-003** Page requests still make zero Strava calls.

## Assumptions

- Strava's photo URLs are publicly loadable by browsers without authentication.
  To verify in planning against a real (non-secret) URL shape.
- Strava's default picture is recognizable (commonly a relative
  `avatar/athlete/large.png` value). To verify in planning without exposing token
  contents.

## Clarifications

### Session 2026-09-30 (operator)

- **Q1** Freshness? → Refresh once per day: use the URL saved at authorization and
  fetch each athlete's current profile at most once per day (about one extra
  request per athlete per day, well within the 1,000/day read limit).
- **Q2** Monthly winners? → Yes, winner entries carry a photo too.
- **Q3** Fallback? → Strava photo, then the community storage photo, then colored
  initials.
- **Q4** Earlier athletes? → Show their photos; the operator announces the change to
  the community and removes anyone who objects.
