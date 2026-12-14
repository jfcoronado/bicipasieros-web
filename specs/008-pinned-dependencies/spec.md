# Feature Specification: Pinned dependencies

**Feature:** `008-pinned-dependencies`
**Status:** Implemented — not deployed
**Created:** 2026-09-30
**Sibling:** `bicipasieros-function/specs/009-pinned-dependencies/` (same policy)

## Intent

Both repositories list dependencies without versions (`Flask`, `requests`, …). Every
deploy therefore installs whatever versions are newest that day, including indirect
packages, so an unrelated push can ship an untested major release to production. On
Azure the web app's packages are installed by Azure itself, with a Python version not
visible to CI. This feature makes every install reproducible and verified, and adds a
controlled way to receive updates.

## User scenarios and testing

### US1 — Deploys install exactly what CI tested (P1)

As the operator, I want production to run the same package versions the tests ran
on, so that a push cannot break the site through an unrelated upgrade.

**Independent test:** Install from the lock in a clean environment for each supported
Python version and run the test suite; compare installed versions with the lock.

1. Given the lock file, when CI or Azure installs dependencies, then every package,
   direct and indirect, is installed at the recorded version.
2. Given a package whose download does not match its recorded hash, then the install
   fails instead of continuing.
3. Given the web app's Python on Azure is any version from 3.10 to 3.13, then the lock
   installs.

### US2 — Updates arrive as tested pull requests (P2)

As the operator, I want updates proposed monthly in one pull request with test
results, so that I choose when to take them.

**Independent test:** Trigger a Dependabot version check and verify a pull request
whose CI runs the tests without deploying.

1. Given the monthly schedule, then Dependabot opens at most one grouped pull request
   per repository with version updates.
2. Given a pull request, then CI runs the tests and does not deploy.
3. Given a merged pull request, then the normal push-to-`main` deploy runs.
4. Given a security advisory for a pinned package, then Dependabot security updates
   still propose a fix without waiting for the monthly run (if security updates are
   enabled for the repository).

### US3 — Updating is one documented command (P3)

1. Given the documented command, when the operator or an agent regenerates the lock
   from the list of direct dependencies, then the result is a complete lock with
   hashes for the supported Python versions.

### Edge cases

- A package with platform- or version-specific dependencies (markers) must install
  correctly on every supported Python.
- Dependabot may not be able to regenerate a lock produced by `uv`; the fallback must
  be documented.
- The function installs for Linux x86_64 with binary wheels only.

## Requirements

- **FR-001** Every installed package MUST be pinned to an exact version with SHA-256
  hashes, including indirect dependencies.
- **FR-002** The web lock MUST install on Python 3.10–3.13; the function lock on the
  Function runtime (3.11, Linux x86_64, binary wheels).
- **FR-003** Direct dependencies MUST be listed separately from the lock, and one
  documented command MUST regenerate the lock.
- **FR-004** Dependabot MUST propose version updates monthly, grouped into one pull
  request per repository.
- **FR-005** Pull requests MUST run the tests without deploying; deploys stay on push
  to `main`.
- **FR-006** No application behavior changes; all existing tests pass with the pinned
  versions.
- **FR-007** README and `AGENTS.md` MUST document the lock, the update command and the
  Dependabot flow.

## Success criteria

- **SC-001** Two installs from the same commit produce identical package versions.
- **SC-002** A tampered package fails installation.
- **SC-003** Dependabot opens a grouped pull request whose CI runs the tests and does
  not deploy.

## Clarifications

### Session 2026-09-30 (operator)

- **Q1** Scope? → Full lock, including indirect packages.
- **Q2** Hashes? → Yes, verified on every install.
- **Q3** Updates? → Dependabot monthly, grouped; pull requests run tests only.
- **Q4** Web Python on Azure unknown? → One lock valid for 3.10–3.13.
