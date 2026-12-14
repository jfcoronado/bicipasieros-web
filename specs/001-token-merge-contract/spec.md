# Feature Specification: Tolerant athlete authorization merge

**Feature:** `001-token-merge-contract`
**Status:** Implemented
**Created:** 2026-09-29
**Sibling:** `bicipasieros-function` (reader/updater of the same `tokens.json`)

## Intent and baseline drift

`tokens.json` is shared by this app, which adds and reauthorizes athletes, and the
Function, which refreshes expired tokens. The Function (its specs 002 and 004)
reads the blob tolerantly: it keeps records it cannot identify, compares athletes
by string ID, and resolves duplicate records for one athlete. This app's
authorization save assumes every stored record is well formed and compares raw
IDs. As a result:

- one record without a usable athlete ID, which the Function deliberately
  preserves, makes every subsequent athlete authorization fail;
- a stored ID of `"123"` and a new ID of `123` are treated as two athletes,
  leaving a stale duplicate record behind;
- a blob whose root is neither an array nor an object fails with an unclear error.

This violates baseline US2 and SC-003 (repeated authorization leaves exactly one
current record per athlete). This feature makes the app's write rules match the
Function's read rules so both apps apply one `tokens.json` contract.

## User scenarios and testing

### US1 — Authorize despite unrecognized records (P1)

As an athlete, I want my authorization to succeed even when the shared credential
store contains a record that neither app can identify, so that one bad entry does
not block everyone from joining the ranking.

**Why this priority:** Today a single malformed record blocks all new
participants, which disables the app's enrollment path.

**Independent test:** Seed a fake token store with a valid athlete, a record
without an `athlete` object, and a record with a blank ID; complete a mocked
callback; verify the new athlete is saved and the other records are unchanged.

1. Given the store contains records without a usable athlete ID, when a new
   athlete completes authorization, then the athlete is saved and every
   unrecognized record remains unchanged.
2. Given the store contains records without a usable athlete ID, when an
   existing athlete reauthorizes, then that athlete's record is replaced and
   every unrecognized record remains unchanged.

### US2 — Keep exactly one current record per athlete (P1)

As a community member, I want each athlete to have a single current
authorization, so that the ranking uses their latest credentials and never
counts them twice.

**Why this priority:** Duplicate or stale credential records cause failed
synchronization runs and contradict baseline SC-003.

**Independent test:** Seed stored IDs as integers and strings, including
duplicate records for the reauthorizing athlete; complete a mocked callback;
verify the resulting records per athlete ID.

1. Given a stored record with ID `"123"`, when Strava returns athlete `123` for
   a new authorization, then the store contains exactly one record for athlete
   123: the new one.
2. Given several stored records for the reauthorizing athlete, when the
   authorization is saved, then all of them are replaced by the single new
   record, stored at the position of the first one.
3. Given duplicate records for a different athlete, when another athlete
   authorizes, then those duplicates are left unchanged; the Function collapses
   them on its own next token save.
4. Given an existing athlete reauthorizes, then that athlete keeps their
   position in the store and a new athlete is added at the end.

### US3 — Refuse to write when the store or payload is unusable (P2)

As an operator, I want authorization to fail visibly, without writing, when the
credential store or Strava's response cannot be interpreted, so that credentials
are never lost or overwritten by a guess.

**Why this priority:** Rare, but a wrong write here can erase every athlete's
credentials.

**Independent test:** Seed unusable stores and a payload without an athlete ID;
complete mocked callbacks; verify a generic HTTP 500 and zero store writes.

1. Given the stored root is neither an array nor a single object, or is not valid
   JSON, when an athlete authorizes, then the callback returns the generic HTTP
   500 response and the store is not written.
2. Given Strava's exchange response has no usable athlete ID, when the callback
   runs, then it returns the generic HTTP 500 response and the store is not
   written.
3. In both cases, the logged error names the problem without credential values.

### Edge cases

- The store does not exist yet (first authorization ever).
- The store holds the legacy single-object root.
- An ID is a boolean, float, `null`, or blank or whitespace-only string.
- The same athlete appears as both integer and string IDs.
- An unrecognized record is not an object at all (for example a string or number).
- The Function saves refreshed tokens between this app's read and write.
- Two athletes authorize at the same time.
- A replayed callback repeats a completed authorization (already rejected by
  state validation; unchanged by this feature).

## Requirements

### Functional requirements

- **FR-001** An athlete ID MUST be treated as usable only when it is an integer
  (not a boolean) or a non-blank string, matching the Function's rule.
- **FR-002** Athlete identity MUST be compared as the string form of the ID, so
  `123` and `"123"` are the same athlete. Stored ID types MUST NOT be rewritten.
- **FR-003** Records without a usable athlete ID MUST be preserved unchanged on
  every write.
- **FR-004** A reauthorizing athlete's current record MUST be replaced by the new
  payload exactly as Strava returned it, and every other record with the same
  athlete ID MUST be removed.
- **FR-005** Records for all other athletes, including any duplicates among
  them, MUST be preserved unchanged.
- **FR-006** An existing athlete MUST keep their first stored position; a new
  athlete MUST be added after all existing records.
- **FR-007** When the stored root is not a JSON array or object, the app MUST NOT
  write the store and MUST fail the callback with the generic HTTP 500 response.
- **FR-008** When the Strava payload lacks a usable athlete ID, the app MUST NOT
  write the store and MUST fail the callback with the generic HTTP 500 response.
- **FR-009** Existing guarantees remain: a legacy single-object root is
  normalized to an array on write, and conditional writes with bounded retries
  preserve concurrent authorizations and Function token refreshes.
- **FR-010** Logs MUST NOT contain token values or complete token payloads.
- **FR-011** Both repositories' `AGENTS.md` §5 MUST describe the same
  `tokens.json` rules, and the known-drift notes in both §9 MUST be removed.

### Key entities

- **Recognized authorization:** A token record whose athlete ID is usable; keyed
  by the string form of that ID.
- **Unrecognized record:** Any array element without a usable athlete ID; opaque
  to both apps and preserved as-is.

## Success criteria

- **SC-001** 100% of authorizations succeed when the store contains unrecognized
  records, and those records are unchanged afterwards.
- **SC-002** After any authorization, exactly one record exists for that athlete's
  ID, regardless of stored ID types.
- **SC-003** Every record not belonging to the authorizing athlete is unchanged
  after the write.
- **SC-004** An unusable store or Strava payload results in zero store writes and a
  generic error to the athlete.
- **SC-005** On its next run after an authorization, the synchronization service
  uses the newly written credentials for that athlete.

## Assumptions

- Strava returns the athlete ID as an integer; this app stores it unchanged.
- The Function needs no behavior change: it already applies FR-001–FR-003 and
  collapses duplicates on its own writes. Its conformance with this contract is
  recorded in `bicipasieros-function/specs/005-token-merge-contract/`.
- No migration is needed: the new rules accept every store the current code
  accepts, plus the cases it currently rejects.

## Clarifications

### Session 2026-09-29 (operator)

- **Q1** When the reauthorizing athlete already has several records? → Replace
  all of them with the single new record, at the first one's position.
- **Q2** Duplicates belonging to other athletes? → Leave them untouched. This app
  only changes the authorizing athlete's records; the Function already collapses
  duplicates with its latest-`expires_at` rule on its next save, and applying
  that rule here could let another athlete's unorderable conflict block this
  authorization.
- **Q3** Stored root unusable (not an array/object, or invalid JSON)? → Fail the
  callback with the generic HTTP 500 and do not write, matching the Function.
- **Q4** How the Function repository records this contract? → A short
  `specs/005-token-merge-contract/` pointing to this spec, with conformance tests
  and no Function behavior change.
