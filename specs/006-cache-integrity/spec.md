# Feature Specification: Visible cache failures

**Feature:** `006-cache-integrity`
**Status:** Implemented
**Created:** 2026-09-30

## Intent and baseline drift

Baseline FR-009 says a missing cache degrades to an empty leaderboard, but other
storage or JSON failures must stay observable rather than look like valid data.
`AGENTS.md` §9 notes one known gap. Probing both pages on 2026-09-30 with
malformed snapshots showed more:

| Cache content | `/` today | `/athlete_of_the_month` today |
| --- | --- | --- |
| Valid JSON whose root is not an object | 200, "Aún no hay datos del ranking" | 200, empty months |
| `data` is not a list | 200, a podium of blank athletes | 200 |
| A row that is not an object or has no name | 200, blank entries | 200 |
| `monthly_leaders` is not an object | 500 crash | 200, "no disponible" |
| Invalid JSON, or storage unavailable | 500, Flask's default English page | 500, same |

Corrupt data is either presented as a plausible ranking or produces an unstyled
English error. This feature makes every failure visible, understandable in
Spanish, and never mistaken for real data. It adds no Function change: the
Function is the only writer, and it publishes valid snapshots.

## User scenarios and testing

### US1 — Visitors see an honest message when the ranking can't be read (P1)

As a community member, I want a clear message when the ranking is temporarily
unavailable, instead of an empty or garbled ranking.

**Why this priority:** Misleading data is worse than no data.

**Independent test:** Serve each malformed snapshot and storage failure through a
fake storage client and check the status code and page text on both pages.

1. Given the cache cannot be read or parsed, or its structure is invalid, when a
   visitor opens either page, then they get HTTP 503 and a page in the site's
   design, with navigation and no athlete data, saying "El ranking no está
   disponible en este momento. Vuelve a intentarlo en unos minutos." 
2. Given no cache exists yet (first run), then the existing empty state is kept
   (baseline FR-009, SC-005).

### US2 — Operators can tell what went wrong (P1)

As the operator, I want each failure logged with its kind, so that I can fix it
quickly.

**Why this priority:** A friendly page must not hide the problem from the operator.

**Independent test:** Trigger each failure and inspect the captured log.

1. Given any failure in US1, then one error is logged naming the failure kind
   (storage unavailable, invalid JSON, invalid structure and which field), with no
   cache contents or secrets.

### US3 — A problem in a secondary part doesn't take the page down (P2)

As a community member, I want the ranking to stay available when only a secondary
part of the data is malformed.

**Why this priority:** It prevents a small defect from causing a full outage.

**Independent test:** Serve snapshots where only secondary fields are malformed.

1. Given valid ranking rows but malformed monthly winners, then the leaderboard
   shows the ranking and its sidebar says the monthly winners are unavailable,
   while the monthly page shows the unavailable page. The problem is logged.
2. Given one or more malformed rows in an otherwise valid ranking, then the whole
   ranking counts as invalid (US1), because dropping rows would silently remove an
   athlete or move others up.

### Edge cases

- Root is a list, string, number, `null` or boolean.
- `data`, `monthly_leaders` or `elevation_monthly_leaders` of the wrong type.
- Rows with non-numeric totals, missing or empty names, negative values.
- `last_updated` missing or not a string (already shown as `N/A`).
- Empty `data` list in a valid object (a real "no athletes yet" state).
- Storage timeouts and authentication failures.

## Requirements

- **FR-001** A missing cache MUST keep the documented empty state.
- **FR-002** Unreadable storage, invalid JSON, a non-object root, or an invalid
  ranking structure MUST show the unavailable page on both pages, never an empty or
  partial ranking. The unavailable page MUST return HTTP 503.
- **FR-003** Each failure MUST be logged once per request, with its kind and the
  offending field, and without cache contents or secrets.
- **FR-004** Malformed monthly winner maps MUST hide only the leaderboard sidebar's
  winners and make the monthly page unavailable; any malformed ranking row MUST make
  the whole ranking invalid.
- **FR-005** The unavailable page MUST use the shared layout, Spanish copy and
  navigation, and make zero Strava calls or storage writes.
- **FR-006** `AGENTS.md` §9's cache item MUST be removed and baseline FR-009
  clarified.

## Success criteria

- **SC-001** 0 of the probed malformed snapshots render athlete data or a "no data
  yet" message.
- **SC-002** 100% of failures produce exactly one log entry naming the failure kind.
- **SC-003** No visitor ever sees Flask's default English error page for cache
  problems.

## Clarifications

### Session 2026-09-30 (operator)

- **Q1** Unavailable page? → A friendly Spanish page in the site's design, HTTP 503.
- **Q2** Malformed monthly winners? → Keep the ranking and hide the sidebar winners;
  the monthly page is unavailable.
- **Q3** Malformed rows? → The whole ranking counts as invalid; never drop rows.
