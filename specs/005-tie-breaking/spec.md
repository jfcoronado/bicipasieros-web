# Feature Specification: Tie-breaking rule

**Feature:** `005-tie-breaking`
**Status:** Implemented
**Created:** 2026-09-30
**Sibling:** `bicipasieros-function/specs/007-tie-breaking/` (computes the ranking and winners)

## Intent and baseline drift

`AGENTS.md` §9 in both repositories lists tie-breaking as undefined. Today:

- **Annual ranking (Function):** athletes are sorted by distance rounded to 0.01
  km; equal values keep the order of `tokens.json`, which is roughly the order in
  which athletes connected. Positions are always sequential (1, 2, 3, 4), so two
  athletes with the same distance get different positions for no visible reason.
- **Monthly winners (Function):** the first athlete in that same order wins an
  exact tie. Raw metres are compared, so ties are rare, but the result is arbitrary.
- **Altimetría view (web):** the browser re-sorts by elevation; ties keep the
  distance order, and positions are sequential.
- **Most common real tie:** athletes with no rides yet all have 0 km and appear
  in connection order with different positions.

This feature defines one explicit, explainable rule used by both apps.

## User scenarios and testing

### US1 — Equal totals are ranked fairly and predictably (P1)

As a community member, I want athletes with the same total to be ordered by a
rule I can understand, so that the ranking feels fair.

**Why this priority:** It is the core of the feature and affects the public
ranking.

**Independent test:** Rank fixed fixtures with ties on the primary metric and on
the tie-breakers, in both repositories, and compare positions and order.

1. Given two athletes with the same distance, when the ranking is published, then
   the one with more elevation is listed first and gets the better position.
2. Given two athletes with the same distance and the same elevation, then they
   share the position (for example 1, 2, 2, 4) and are listed alphabetically by
   name.
3. Given a shared position on the podium, then the podium shows both athletes in
   that place and the next place is skipped (two in 2nd place, none in 3rd).
4. Given the same fixture in any input order, then the published ranking is
   identical (the result never depends on `tokens.json` order).
5. Given athletes with 0 km and 0 m, then they share one position and are listed
   alphabetically.

### US2 — The Altimetría view uses the same rule (P1)

As a community member switching the leaderboard to Altimetría, I want ties there
to follow the same rule.

**Why this priority:** A different rule per view would look inconsistent.

**Independent test:** Load a snapshot with elevation ties in the browser, switch
to Altimetría, and compare with the rule.

1. Given two athletes with the same elevation, when the visitor selects Altimetría,
   then more distance goes first; if distance is also equal they share the position
   and are listed alphabetically.

### US3 — Monthly winner ties are decided by the rule (P2)

As a community member, I want a tied month to have a winner chosen by a stated
rule, not by chance.

**Why this priority:** Exact monthly ties are rare.

**Independent test:** Compute winners from monthly totals with exact ties in each
category.

1. Given two eligible athletes with the same monthly total in a category, then the
   winner is the one with more of the other category that month (elevation for a
   distance tie, distance for an elevation tie); if that is also equal, the name
   that comes first alphabetically wins.
2. Given a tie between an athlete who already won that category and one who has
   not, then the existing uniqueness rule still applies first.

### Edge cases

- Three or more athletes tied, including a tie across the podium boundary (3rd and
  4th).
- Ties on every tie-breaker (identical totals and equal names).
- Values that differ only below display precision (5,234.61 vs 5,234.64 km):
  they count as equal.
- Snapshots published before this feature, read by the new web app.
- The web podium when two athletes share a place (if shared places are chosen).

## Requirements

- **FR-001** The annual ranking MUST order athletes by distance, then elevation
  (both descending), then name alphabetically (ignoring case and accents), then
  Strava athlete ID as a last-resort technical fallback; never by storage order.
- **FR-002** Athletes with equal distance and equal elevation MUST share a
  position, and the next position MUST be skipped (1, 2, 2, 4). Names and IDs only
  decide the listing order within a shared position.
- **FR-003** The web Altimetría view MUST apply the same rule with elevation as the
  primary metric.
- **FR-004** Among eligible athletes (after the existing uniqueness rule), the
  monthly winner MUST be the highest total in the category, then the highest total
  in the other category that month, then the alphabetically first name, then the
  lowest athlete ID.
- **FR-005** Equality MUST be judged at display precision: distance to 0.1 km and
  elevation to 1 m, for annual and monthly totals. Published values keep their
  current precision.
- **FR-008** The published `rank` field MAY repeat for shared positions; the web app
  MUST display repeated ranks correctly, including on the podium.
- **FR-006** Both repositories' `AGENTS.md` MUST state the rule identically and
  remove the tie-breaking item from §9.
- **FR-007** The web app MUST remain correct for snapshots published before this
  feature.

## Success criteria

- **SC-001** The same set of totals always produces the same published ranking,
  whatever the storage order.
- **SC-002** The leaderboard and the Altimetría view never disagree with the
  written rule on any tie in the tests.
- **SC-003** Every tie case listed in the edge cases is covered by a test in the
  repository that computes it.

## Clarifications

### Session 2026-09-30 (operator)

- **Q1** Annual order for equal distance? → More elevation first, then name
  alphabetically (in the Altimetría view: more distance first, then name).
- **Q2** Numbering? → Shared positions (1, 2, 2, 4) when distance and elevation
  are both equal; names only order the listing.
- **Q3** Monthly tie? → More of the other category that month, then name
  alphabetically. One winner per month; no data-format change.
- **Q4** Precision? → As shown on the page: 0.1 km and 1 m.
- Derived, recorded for traceability: a last-resort fallback by Strava athlete ID
  keeps the result deterministic when names are also equal; names compare ignoring
  case and accents.
