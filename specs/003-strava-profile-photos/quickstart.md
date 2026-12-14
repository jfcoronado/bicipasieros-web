# Quickstart: verify profile photos

## Deploy order

1. Deploy `bicipasieros-function` (spec 006) first and wait for its next hourly
   run, which publishes `photo_url`.
2. Deploy this app. Deploying it first is also safe: avatars keep showing storage
   photos and initials until the fields appear.

## Browser check with a local preview

Use a throwaway preview script (see spec 002 `quickstart.md`) whose snapshot sets:
one athlete with a loadable https `photo_url`; one with a broken https `photo_url`
but an existing storage photo; one with a broken `photo_url` and no storage photo;
and the same three cases for monthly winners.

| # | Check | Result (2026-09-30) |
| --- | --- | --- |
| 1 | Loadable Strava photo shows (US1 1) | Pass: podium and monthly card show the photo |
| 2 | Broken Strava photo falls back to the storage photo (US1 3) | Pass: second request loads the storage photo |
| 3 | No photo at all shows initials, no broken icon (US1 2, SC-002) | Pass on the leaderboard, sidebar and monthly page |
| 4 | After switching to Altimetría, cloned rows keep the same chain | Pass: re-rendered podium shows the Strava photo |
| 5 | Monthly page has no logo fallback (FR-007) | Pass: winners without photos show initials in the gold ring |

Note: a screenshot taken right after load can still show initials for the
fallback case while the second image loads.

## After deploy

On the live site, open `/` and `/athlete_of_the_month` after the Function has
published photos: athletes with a Strava picture show it, and nobody shows a broken
image. The Function's `quickstart.md` has a count-only script for checking what
Strava's default picture looks like in real records.
