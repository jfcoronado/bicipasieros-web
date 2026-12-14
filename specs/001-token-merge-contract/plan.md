# Implementation Plan: Tolerant athlete authorization merge

**Spec:** `specs/001-token-merge-contract/spec.md`
**Sibling:** `bicipasieros-function/specs/005-token-merge-contract/`

## Technical context

- Python 3.12 (CI), Flask, `azure-storage-blob`; no new dependencies.
- Only touchpoint: `save_tokens` in `utils.py`, called once from
  `exchange_token` in `app.py` with Strava's exchange payload (a single object).
- `app.py` already catches every exception from `get_access_token`/`save_tokens`,
  logs it with `app.logger.exception` and returns the generic
  `"Unable to complete Strava authorization.", 500`. No route change is needed for
  US3; raising from `save_tokens` produces the required response.
- `test_app.py` currently covers OAuth state only. Nothing tests `save_tokens`.

## Design

Mirror the Function's helpers (`main_script.py` `parse_token_records` and
`has_athlete_identity`) so both apps apply one rule set. No shared package is
introduced: the two apps deploy separately and the helpers are a few lines each.

1. `has_athlete_identity(record)`: true only for a dict whose `athlete` is a dict
   whose `id` is an `int` (checked with `type(...) is int`, so booleans are
   rejected) or a non-blank `str`. Same definition as the Function (FR-001).
2. `parse_token_records(blob_data)`: `json.loads`; a dict root becomes `[dict]`; a
   list is returned as is; anything else raises
   `ValueError("Token blob must contain an array or legacy object.")`. Invalid JSON
   raises `json.JSONDecodeError`, whose message holds only a position, never blob
   content (FR-007, FR-010).
3. `merge_authorization(records, new_token)`: walk `records` once, comparing
   `str(record["athlete"]["id"])` for identified records only. Put `new_token` at
   the first matching position, drop later matches, keep every other element
   (unrecognized records, other athletes and their duplicates) in place. Append
   `new_token` if there is no match (FR-002 to FR-006).
4. `save_tokens(new_token)`: accept the single payload the callback passes. The
   previous list form had no caller, and an empty list would have bypassed
   validation, so it is removed (implementation finding). Before any storage call,
   check the payload with `has_athlete_identity`; if it fails,
   raise `ValueError("Strava authorization payload has no usable athlete ID.")`
   (FR-008). Inside the existing 5-attempt ETag loop, replace the dict-rebuild with
   `parse_token_records` plus `merge_authorization`. The
   create-if-missing branch (`overwrite=False`), the `IfNotModified` ETag
   condition, the retries and the final `RuntimeError` are unchanged (FR-009).

Stored values are never re-typed: IDs are converted to strings only for comparison,
and `new_token` is written exactly as received (FR-002, FR-004).

Error messages are fixed strings, and no helper logs anything. The only log line
remains `app.logger.exception("Error exchanging Strava authorization code")`, whose
traceback carries the exception message and source lines, not local variables
(FR-010).

## Constitution checks (AGENTS.md §7)

- **Does this affect the Function App or a blob contract?** It aligns this app's
  writes with rules the Function already applies. No field, unit, name or ID type
  changes. The Function records the contract and adds conformance tests in its
  spec 005, with no behavior change.
- **Could it expose or overwrite credentials?** It deliberately removes stale
  duplicate records of the reauthorizing athlete only (operator decision Q1). It
  writes nothing when the root or payload is unusable, where today an unusable
  root crashes and an unrecognized record blocks writes. Error text is fixed and
  contains no token values.
- **Does it add a web-request dependency on Strava?** No. The callback already
  calls Strava once for the code exchange; page routes are untouched.
- **Migration, backward compatibility, rollback?** No migration: every store the
  current code accepts is accepted, and the output keeps the same schema. Stores
  written by the new code are readable by the current Function and by the previous
  web release. Rollback is a revert of `utils.py`, with no data repair.
- **Which scenarios prove the outcome?** US1 1–2, US2 1–4 and US3 1–3 as unit
  tests (see Testing), plus the Function's spec 005 conformance tests.

## Testing strategy

All tests go in `test_app.py`, patching `utils.token_blob_client` with a
`MagicMock` whose downloads return JSON fixtures and whose `upload_blob` records
the written payload. No live Strava or Azure access.

- **Guard existing behavior first (FR-009):** missing blob creates with
  `overwrite=False`; `ResourceExistsError` retries and merges; legacy object root is
  written as an array; `ResourceModifiedError` retries with a fresh read and keeps
  the concurrent record; five failed attempts raise. These pass on the current code
  and must keep passing.
- **US1:** fixtures include the Function's full invalid-record list (`None`, `4`,
  `"invalid"`, `[]`, `{}`, records with `athlete` `None`/`[]`/`{}`, and `id` values
  `None`/`[]`/`{}`/`True`/`""`/`"  "`), for both a new and a reauthorizing athlete.
  The written array must hold every one of them at its original index.
- **US2:** stored `"123"` plus new `123`; three records for the athlete at
  indexes 0, 2 and 4; another athlete's duplicate pair left identical; an existing
  athlete keeps index 1 while a new athlete is appended.
- **US3:** roots `null`, `4`, `"invalid"`, `true` and a non-JSON body raise with
  no `upload_blob` call; payloads without a usable ID raise before any
  `exists`/`download_blob` call. Route tests with a mocked `get_access_token` and
  the real `save_tokens` assert HTTP 500 with the generic body, and `assertLogs`
  output containing no fixture token values.

Run the suite with `python -m unittest test_app -v`. Also run the Function's suite
for the spec 005 conformance tests (see its plan).

## Deployment and rollback

The web change can deploy independently: the Function's behavior is unchanged and
already accepts every store this code writes. Push the Function's spec 005 tests
and documentation in the same session so both `AGENTS.md` files agree when the
drift notes are removed. Pushing `main` in either repository deploys to
production. Roll back by reverting the web commit.
