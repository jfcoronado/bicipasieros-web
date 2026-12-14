# Tasks: Tolerant athlete authorization merge

**Spec:** `specs/001-token-merge-contract/spec.md` · **Plan:** `specs/001-token-merge-contract/plan.md`

## Setup and foundation

- [x] T001 Add a token-store test fixture in test_app.py: patch `utils.token_blob_client`, serve JSON downloads with an ETag and capture the `upload_blob` payload and arguments.
- [x] T002 Add regression tests for the retained guarantees (FR-009) in test_app.py: create-once with `overwrite=False`, `ResourceExistsError` retry, legacy object root written as an array, `ResourceModifiedError` retry keeping the concurrent record, and `RuntimeError` after five attempts. Confirm they pass on the current code.
- [x] T003 Add `has_athlete_identity` and `parse_token_records` in utils.py, matching the Function's definitions (FR-001, FR-007).

## US1 — Authorize despite unrecognized records (P1)

- [x] T004 [US1] Add tests in test_app.py for a new and a reauthorizing athlete saved alongside the Function's full invalid-record fixture list, asserting every unrecognized record stays unchanged at its index (US1 scenarios 1–2, FR-003, SC-001). Confirm they fail on the current code.
- [x] T005 [US1] Add `merge_authorization` in utils.py and use it with `parse_token_records` in `save_tokens`, matching only identified records and keeping all others in place. Make T004 pass.

## US2 — Keep exactly one current record per athlete (P1)

- [x] T006 [US2] Add tests in test_app.py for stored `"123"` replaced by new `123`, several records for the athlete collapsed into the first position, another athlete's duplicates left unchanged, and an existing athlete keeping position while a new athlete is appended (US2 scenarios 1–4, FR-002, FR-004 to FR-006, SC-002, SC-003).
- [x] T007 [US2] Complete string-ID matching, removal of later matches and append-when-absent in `merge_authorization` in utils.py. Make T006 pass.

## US3 — Refuse to write when the store or payload is unusable (P2)

- [x] T008 [US3] Add tests in test_app.py: roots `null`/`4`/`"invalid"`/`true` and a non-JSON body raise with no upload; payloads without a usable athlete ID raise before any blob call; callback route tests with mocked `get_access_token` return the generic HTTP 500, and captured logs contain no fixture token values (US3 scenarios 1–3, FR-007, FR-008, FR-010, SC-004).
- [x] T009 [US3] Validate every new payload with `has_athlete_identity` before storage access in `save_tokens` in utils.py, raising a fixed message. Make T008 pass.

## Cross-repository and polish

- [x] T010 Complete ../bicipasieros-function/specs/005-token-merge-contract/tasks.md T001–T002 (Function conformance tests, SC-005).
- [x] T011 [P] Update AGENTS.md §5 to describe the shared `tokens.json` rules as implemented and remove the token-merge drift note from §9 (FR-011).
- [x] T012 [P] Update ../bicipasieros-function/AGENTS.md §5 to the same wording and remove its §9 drift note (FR-011; Function spec 005 T003).
- [x] T013 Run `python -m unittest test_app -v` and the Function suite, run `git diff --check` in both repositories, confirm no real credentials in fixtures or diffs, and record convergence evidence below.

## Convergence evidence

- Retained guarantees / FR-009: the six `RetainedTokenStoreTests` (create-once,
  create race, legacy root, ETag condition, concurrent change retry, five-attempt
  limit) passed on the original code before `utils.py` changed, and still pass.
- US1 / FR-001, FR-003 / SC-001: `UnrecognizedRecordTests` failed on the original
  code (the merge raised on records without `athlete.id`) and now pass with the
  Function's full invalid-record list kept at their original indexes.
- US2 / FR-002, FR-004–FR-006 / SC-002, SC-003: `test_string_id_is_replaced_by_equal_integer_id`
  and `test_all_records_for_athlete_collapse_into_first_position` failed on the
  original code and now pass. The other-athlete-duplicates and position tests
  passed before and after, confirming no change to records outside the
  authorizing athlete.
- US3 / FR-007, FR-008, FR-010 / SC-004: the unsupported-root and payload tests
  failed on the original code (unclear `TypeError`/`KeyError`, storage accessed
  first) and now pass. Callback tests show the generic HTTP 500 body, no upload,
  and logs free of every fixture token value.
- Implementation finding: `save_tokens` accepted a list, and an empty list skipped
  validation. The list form had no caller, so it was removed; plan.md updated.
- SC-005 / T010: bicipasieros-function spec 005 conformance tests pass (47 tests).
- FR-011: both `AGENTS.md` §5 carry an identical shared-rules list (verified with
  `diff`), and both §9 drift notes are removed.
- `python -m unittest test_app` runs 21 tests, all passing, on local Python 3.14
  with mocked Strava and Azure; CI uses 3.12. `git diff --check` passes in both
  repositories, and fixtures contain only `test-` placeholder credentials.
- Not yet deployed; pushing `main` deploys to production.
