# Feature Specification: Modern leaderboard redesign

**Feature:** `002-modern-leaderboard`
**Status:** Implemented
**Created:** 2026-09-30
**Design reference:** "Ranking Bicipasieros Redesign" mockup (phone light, phone dark,
desktop), approved by the operator on 2026-09-30. Its names and figures are sample
data; its layout, hierarchy, colors, type and copy are the target.

## Intent

The leaderboard works but looks dated. It is a five-column table that scrolls
sideways on phones, and its two pages each carry different copies of the same
styles. It has no dark mode or navigation, and no visible way for a new athlete to
join. This feature gives the leaderboard the approved modern design and a shared
look for the whole app, using only the data the app already receives. It changes
no shared storage contract and needs no change in `bicipasieros-function`.

## User scenarios and testing

### US1 — Read the ranking comfortably on a phone (P1)

As a community member on my phone, I want to see who leads and where I stand
without scrolling sideways, so that checking the ranking is quick and pleasant.

**Why this priority:** Most visitors arrive from a shared link on a phone; the
table layout is the main pain today.

**Independent test:** Render `/` from a fixed snapshot at a 390 px wide viewport
and check the content, order, and absence of horizontal scrolling.

1. Given a valid snapshot with at least three athletes, when a visitor opens `/`
   on a phone, then the top three appear as a podium showing position, name,
   avatar and total, and every other athlete appears as a row showing position,
   avatar, name, total, a bar relative to the leader, ride count and the other
   metric.
2. Given any snapshot, the page never scrolls horizontally at 360 px width or
   wider.
3. Given fewer than three athletes, then the podium shows only the positions that
   exist and nothing else breaks.
4. Given no snapshot yet (first run), then the page shows a friendly empty state
   and `N/A` as the update time, as in baseline US1.

### US2 — Compare by distance or elevation, and find an athlete (P1)

As a community member, I want to switch the ranking between distance and elevation
and search for a name, so that I can find myself or a friend quickly.

**Why this priority:** Sorting and search already exist; the redesign must keep
them and make them easier to use.

**Independent test:** Load a fixed snapshot in a browser, switch the metric and
type searches, and verify order, numbering and results.

1. Given the ranking, when the visitor selects Altimetría, then the podium, rows,
   positions and bars all reorder by elevation; selecting Distancia restores the
   distance order.
2. Given a search, when the visitor types part of a name, then only matching
   athletes are shown, each with their real position; matching ignores accents and
   letter case; the podium is hidden while searching.
3. Given a search with no match, then the page says no athlete has that name.
4. Switching metric or searching never reloads the page or changes stored data.

### US3 — See community totals and freshness at a glance (P2)

As a community member, I want to see how much the whole group has ridden and how
recent the data is, so that I feel part of a shared effort and trust the numbers.

**Why this priority:** It adds motivation and trust, but the ranking is usable
without it.

**Independent test:** Render `/` from a fixed snapshot and compare the displayed
totals and update text with values computed from the same snapshot.

1. Given a snapshot, then the page shows total kilometres, total rides, total
   elevation and number of athletes, each computed from the snapshot's rows.
2. Given a snapshot timestamp, then the page shows how long ago it was updated and
   the exact Panama date and time.
3. Given a snapshot older than 3 hours, then the freshness indicator changes from
   the normal state to a visible "Datos con retraso" warning, conveyed by text and
   not by color alone.
4. Given a snapshot time that cannot be parsed or is `N/A`, then no relative time or
   warning is shown.

### US4 — Use the app in light or dark mode with consistent navigation (P2)

As a visitor, I want the app to match my phone's appearance and to move between
pages easily, so that it feels like a modern app.

**Why this priority:** It is part of the approved look, but not required to read
the ranking.

**Independent test:** Open `/` and `/athlete_of_the_month` with the system in light
and dark mode, use the theme control and the navigation, and check contrast and
destinations.

1. Given the system is in dark mode, when a visitor opens any page, then it
   renders in the dark theme; likewise for light.
2. Given the theme control, when the visitor chooses the other theme, then every
   page uses it and the choice is remembered on that device until changed; when
   the device cannot remember it, the device setting is used.
3. Given a phone, then a bottom navigation bar offers Ranking, Del mes and
   Compartir; given a desktop, a top bar offers Ranking, Bicipasiero del Mes,
   Compartir and Conectar con Strava. The current page is marked.
4. Given the monthly page, then it uses the same header, navigation, theme, type
   and colors as the leaderboard, while its content (12 month cards, distance
   winners, `Aún no hay ganador`) stays as in baseline US3. Its content redesign is
   a later feature.
5. In both themes, all text meets WCAG 2.1 AA contrast, and every control is
   reachable and usable with a keyboard and a screen reader.

### US5 — Join and share from the leaderboard (P3)

As a visitor, I want an obvious way to connect my Strava account and to share the
ranking, so that the community grows.

**Why this priority:** Growth features; valuable but independent of reading the
ranking.

**Independent test:** Render `/`, follow the connect action and trigger sharing
with and without a native share sheet available.

1. Given the leaderboard, then a "¿Aún no apareces en el ranking?" section and the
   navigation offer a connect action that starts the existing `/authorize` flow,
   presented according to Strava's brand guidelines.
2. Given the connect action, then a Spanish notice next to it states that
   connecting means the athlete's name and totals will appear publicly in the
   ranking, so connecting is explicit consent.
3. Given a device with a native share sheet, when the visitor chooses Compartir,
   then the share sheet opens with the ranking's title, text and link; otherwise
   the current prefilled WhatsApp link opens.
4. Given desktop, then a sidebar shows the latest completed month's Bicipasiero
   del Mes (from the existing monthly winners) and the three months before it, with
   a link to the monthly page; months without a winner say so.

### Edge cases

- Zero, one or two athletes; many athletes (50+); equal totals (keep the order the
  snapshot provides; tie-breaking stays an open policy question).
- Very long names, names with accents, and names whose initials are not letters.
- Missing `elevation` in a row (treated as 0, as today).
- A snapshot timestamp that is `N/A` or cannot be parsed: show it as is, without a
  relative time.
- January, before any month has a winner: the desktop sidebar shows an empty state.
- A missing athlete photo: colored initials are shown instead.
- JavaScript disabled: the ranking, totals and navigation still render; only
  sorting, search, theme toggle and native sharing need scripts.
- Very narrow (320 px) and very wide (2560 px) screens.

## Requirements

### Functional requirements

- **FR-001** The leaderboard MUST follow the approved mockup's layout, hierarchy,
  colors, type and Spanish copy on phone and desktop widths.
- **FR-002** The page MUST NOT scroll horizontally at widths of 360 px and above.
- **FR-003** The top three athletes MUST be presented as a podium; all others as
  rows with position, avatar, name, active metric, a bar relative to the leader,
  ride count and the other metric.
- **FR-004** Sorting by distance and by elevation MUST reorder podium, rows,
  positions and bars without a page reload.
- **FR-005** Search MUST match any part of a name, ignoring accents and letter case,
  and show each match with its real position.
- **FR-006** Community totals MUST be computed from the snapshot's rows and match
  them exactly after rounding.
- **FR-007** The page MUST show the snapshot time in `America/Panama` and, when it
  can be parsed, how long ago it was.
- **FR-008** Light and dark themes MUST both meet WCAG 2.1 AA text contrast; the
  default follows the device setting, and a manual choice MUST be remembered on
  that device.
- **FR-008a** A snapshot older than 3 hours MUST be flagged with a visible
  "Datos con retraso" text warning; unparseable times show no relative time.
- **FR-008b** Avatars MUST show the athlete's existing photo (baseline FR-011 naming
  rule) and fall back to colored initials when the photo is missing.
- **FR-009** Both pages MUST share one layout, navigation, theme and set of styles.
- **FR-010** The connect action MUST start the existing `/authorize` flow using
  Strava's official, unmodified "Connect with Strava" button (see `research.md`).
- **FR-010a** A Spanish notice next to every connect action MUST state that the
  athlete's name and totals will be shown publicly in the ranking.
- **FR-010b** Pages MUST show Strava's "Powered by Strava" logo, separate from and
  less prominent than the Bicipasieros branding.
- **FR-011** Sharing MUST use the native share sheet when available and fall back to
  the existing WhatsApp link.
- **FR-012** Pull-to-refresh on mobile (baseline US4) and the PWA manifest MUST keep
  working.
- **FR-013** Page requests MUST remain cache-only: no Strava calls and no writes
  (baseline FR-008, SC-004).
- **FR-014** The ranking, totals and navigation MUST render without JavaScript.
- **FR-015** No shared blob contract changes; `cached_data.json` is read as today.

### Key entities

- **Ranked athlete view:** An annual leaderboard entry plus display-only values:
  initials, avatar, and bar length relative to the current leader.
- **Community totals:** Sums of kilometres, rides and elevation, and the athlete
  count, derived from one snapshot.

## Success criteria

- **SC-001** On a 390 px wide phone, a visitor sees the leader and their own
  position (via search) in under 10 seconds without horizontal scrolling.
- **SC-002** 100% of text and controls pass WCAG 2.1 AA contrast in both themes.
- **SC-003** Switching metric or searching updates the view in under 100 ms for 100
  athletes on a mid-range phone.
- **SC-004** Every displayed total equals the sum computed from the snapshot.
- **SC-005** Page requests make zero Strava calls and zero storage writes.
- **SC-006** Both pages look like one product: same header, navigation, theme and
  type.
- **SC-007** 100% of snapshots older than 3 hours display the delay warning, and
  none newer than 3 hours do.

## Assumptions

- The operator approved the mockup as is on 2026-09-30.
- Strava orange stays the brand accent.
- The existing logo image replaces the mockup's "BP" placeholder.
- Future elements that need new data (profile photos from Strava, rank-change
  arrows, athlete pages) are out of scope and need coordinated specs.

## Clarifications

### Session 2026-09-30 (operator)

- **Q1** Monthly winners page scope? → Shared look only: same header, navigation,
  theme and styles; content redesign (elevation toggle, current month, timeline) is
  a later feature (003).
- **Q2** Stale data warning? → Yes, after 3 hours (three missed hourly runs), shown
  as a "Datos con retraso" text notice. This resolves the `AGENTS.md` §9 question
  on cache freshness.
- **Q3** Dark mode? → Follow the device by default, plus a manual toggle remembered
  on that device.
- **Q4** Avatars? → Existing athlete photos with colored-initials fallback.
- **Q5** Strava API Agreement §2.3 limits showing one athlete's data to others
  without explicit consent (found during T001; see `research.md`). → Add a consent
  notice next to the connect action so new athletes consent explicitly. Consent
  from athletes who connected earlier is handled by the operator outside this
  feature.
