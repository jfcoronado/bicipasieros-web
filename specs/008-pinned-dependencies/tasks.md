# Tasks: Pinned dependencies

- [x] T001 [US1] Add a packaging test in test_app.py: every requirement in requirements.txt is pinned with `==` and has hashes, and requirements-direct.txt lists the direct packages (FR-001, FR-003). Confirm it fails.
- [x] T002 [US1] Move today's list to requirements-direct.txt and generate requirements.txt with the uv command from the plan (FR-001, FR-002).
- [x] T003 [US1] Verify clean hash-checked installs on Python 3.10–3.13, run the suite on 3.12 and 3.13, and confirm a tampered hash fails (SC-001, SC-002).
- [x] T004 [US2] Add .github/dependabot.yml (pip and github-actions, monthly, grouped) and a `pull_request` trigger with deploy skipped on pull requests in .github/workflows/main_bicipasieros.yml (FR-004, FR-005).
- [x] T005 Complete ../bicipasieros-function/specs/009-pinned-dependencies/tasks.md T001–T004.
- [x] T006 [US3] Document the lock, the update command, the Dependabot flow and its fallback in README.md and AGENTS.md §8 (FR-007).
- [ ] T007 Run the suite and `git diff --check`, record evidence, deploy, confirm the live site, then trigger a Dependabot check and confirm its pull request runs tests without deploying (SC-003).

## Convergence evidence

- T001: the lock test failed on the unpinned file (5 failures, 1 error), then passed.
- T002 / FR-001–FR-003: requirements-direct.txt keeps the 5 direct packages; the uv
  lock pins 20 packages (15 indirect) with SHA-256 hashes, universal for Python 3.10+.
- T003 / SC-001, SC-002: clean hash-checked installs succeed on Python 3.10.21,
  3.11.16, 3.12.14 and 3.13.15 (all imports load); the full suite passes on 3.12 and
  3.13; two installs on 3.12 produce identical 20-package lists; plain `pip`
  (as used by CI and Azure) installs the lock and rejects a copy with one corrupted
  hash ("THESE PACKAGES DO NOT MATCH THE HASHES").
- T004 / FR-004, FR-005: .github/dependabot.yml (pip and github-actions, monthly,
  one group each) in both repositories; both workflows gained a `pull_request`
  trigger and the deploy job skips pull requests; all YAML files parse.
- T005: Function spec 009 T001–T004 complete (see its evidence).
- T006 / FR-007: AGENTS.md §8 "Dependencies" and README updated in both
  repositories, with the regenerate commands and the Dependabot fallback.
- FR-006: no application code changed; 149 tests pass; `git diff --check` passes.
- Pending T007: deploy, live check, and the first Dependabot pull request.
