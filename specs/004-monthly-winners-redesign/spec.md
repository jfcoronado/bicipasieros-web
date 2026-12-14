# Feature Specification: Monthly winners redesign

**Feature:** `004-monthly-winners-redesign`
**Status:** Implemented
**Created:** 2026-09-30

## Intent

Spec 002 gave the Bicipasiero del Mes page the shared look but kept its old
content. It is a grid of 12 identical cards, distance winners only; the current
month, months still to come and completed months without a winner all read
"Aún no hay ganador". The Function already publishes elevation winners
(`elevation_monthly_leaders`) with photos, but no page shows them. `AGENTS.md` §9
lists this as an open question. This feature redesigns the page's content using
only data already in `cached_data.json`. No shared contract changes.

## User scenarios and testing

### US1 — See both categories' winners (P1)

As a community member, I want to see who won each month by distance and by
elevation, so that climbers are recognized too.

**Why this priority:** Elevation winners are published but invisible today.

**Independent test:** Render the page from a snapshot with different distance and
elevation winners and check both are reachable.

1. Given published winners in both categories, when a visitor opens the page, then
   they can see each completed month's distance winner and elevation winner, each
   with photo, name and value (km or m), using a Distancia / Altimetría switch
   like the leaderboard's; Distancia is selected by default.
2. Given the switch, when the visitor selects Altimetría, then every month shows
   its elevation winner, without a page reload.
3. Given the same athlete won distance in one month and elevation in another, then
   both wins appear.

### US2 — Understand each month's state (P1)

As a community member, I want to tell apart a finished month without a winner, the
month in progress and the months still to come.

**Why this priority:** Today all three look identical, which reads as missing data.

**Independent test:** Render the page with a fixed date in the middle of the year
and check the state of every month.

1. Given the current Panama month, then its card is marked "En curso" and explains
   that the winner is announced when the month ends.
2. Given future months, then they are listed together in one compact, muted line
   ("Próximos meses: …") instead of individual cards.
3. Given a completed month published with no winner (everyone active already won
   that category this year), then the card says so in words, not with the generic
   empty text.
4. Given a completed month with no entry at all (no activity), then the card says
   there was no activity.
5. The page always presents exactly 12 month states for the current Panama year
   (baseline SC-006).

### US3 — Scan the year quickly (P2)

As a community member, I want the most relevant months first and the page easy to
scan on a phone.

**Why this priority:** Presentation; the information is already covered by US1–2.

**Independent test:** Render the page on phone and desktop widths and check order,
emphasis and absence of horizontal scrolling.

1. Given the page, then the month in progress comes first, followed by completed
   months from newest to oldest, and the upcoming-months line last.
2. Given the latest completed month, then its winners are emphasized over earlier
   months.
3. Given a phone width of 320 px or more, then the page never scrolls sideways.

### Edge cases

- January: no completed months yet; only "En curso" and upcoming months.
- December: eleven completed months and one in progress.
- A snapshot from the previous year arriving just after New Year (months keyed to
  the old year): the current year's months show no winners.
- Missing `elevation_monthly_leaders` (older snapshots): elevation shows as not
  available rather than failing.
- Winner entries without `photo_url` or with an unloadable photo: the shared
  avatar fallback applies.
- Missing `N/A` cache (first run).

## Requirements

- **FR-001** The page MUST show distance and elevation winners for every
  completed month, from `monthly_leaders` and `elevation_monthly_leaders`.
- **FR-002** Each winner MUST show the shared avatar (spec 003 chain), name and
  value: kilometres with one decimal for distance, metres with no decimals for
  elevation.
- **FR-003** Each month MUST be shown in exactly one of these states: completed
  with a winner, completed without a winner, completed without activity, in
  progress, upcoming.
- **FR-004** Month states MUST be computed in `America/Panama` time.
- **FR-005** The page MUST account for all 12 months of the current year: one card
  per completed or in-progress month, plus the upcoming months named in one line.
- **FR-009** The category switch MUST behave like the leaderboard's (labelled
  buttons with `aria-pressed`, no reload); without JavaScript both categories'
  winners are shown on each card.
- **FR-006** The layout MUST follow the spec 002 design system, work without
  JavaScript for content, and not scroll horizontally at 320 px and above.
- **FR-007** Spanish copy MUST be used throughout; states MUST be conveyed by text,
  not color alone.
- **FR-008** No shared contract changes; the page reads `cached_data.json` only.

## Success criteria

- **SC-001** Every published winner in either category is visible on the page.
- **SC-002** A visitor can identify the in-progress month and the upcoming months
  without reading dates.
- **SC-003** Zero Strava calls and zero storage writes per page request.
- **SC-004** Contrast and accessibility match spec 002 (WCAG 2.1 AA).

## Clarifications

### Session 2026-09-30 (operator)

- **Q1** Categories? → A Distancia / Altimetría switch like the leaderboard's.
- **Q2** Order? → Newest first: in progress, then completed months newest to
  oldest, then upcoming months.
- **Q3** Upcoming months? → One compact muted line naming them.
- **Q4** Mockup? → Yes. The operator approved the mockup on 2026-09-30.
