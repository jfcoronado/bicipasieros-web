# Ranking Bicipasieros Web App — Agent Specification

## 1. Purpose and authority

This repository is the user-facing Flask application for Ranking Bicipasieros. It authorizes athletes with Strava, persists their OAuth token payloads, and renders leaderboard data produced by the separate `bicipasieros-function` repository.

This file is the repository-level product and engineering specification for coding agents. It records the current system contract and the rules for evolving it with Spec-Driven Development (SDD). For a feature under active development, the feature's artifacts under `specs/` are the source of intent, this file supplies repository context and constraints, and the implementation must satisfy both. When code, tests, and a specification disagree, do not silently choose one: identify the drift and resolve it in the specification before changing behavior.

The normative words MUST, MUST NOT, SHOULD, SHOULD NOT, and MAY indicate requirement strength.

## 2. System boundary

### In scope

- Serve the Spanish-language annual cycling leaderboard, completed-month winner and challenge pages.
- Begin Strava OAuth authorization and validate the callback.
- Store newly issued athlete token payloads safely in shared Azure Blob Storage.
- Read and render the cache published by `bicipasieros-function`.
- Serve the PWA manifest and client-side search, sorting, refresh, and sharing behavior.

### Out of scope

- Fetching Strava activities during a web request.
- Refreshing expired Strava access tokens.
- Calculating rankings or monthly winners.
- Scheduling synchronization jobs.
- Editing the activity cache.

Those responsibilities belong to the sibling `bicipasieros-function` application, checked out locally at `../bicipasieros-function` with its own `AGENTS.md`. A change to a shared blob contract MUST be specified and implemented in both repositories as one coordinated change.

## 3. Architecture and ownership

| Area | File | Responsibility |
| --- | --- | --- |
| Flask entry point | `app.py` | App configuration, PWA manifest, leaderboard and challenge routes, OAuth routes |
| Monthly winner view | `athlete_of_the_month.py` | Route that renders `leaderboard_view.build_monthly` |
| Environment configuration | `config.py` | Validate required settings and parse the secure-cookie flag |
| External services | `utils.py` | Strava token exchange and Azure token/cache blob access; storage and JSON failures raise `CacheUnavailable` |
| Leaderboard view model | `leaderboard_view.py` | Totals, initials, avatar tones, bar lengths, freshness and recent winners derived from one snapshot; shared image URL and number format; `check_ranking`/`check_monthly`/`check_challenges` snapshot validation; challenge view model |
| Shared macros | `templates/_macros.html` | Avatar showing the Strava photo, or colored initials when there is none or it fails to load, used by both pages |
| Unavailable page | `templates/unavailable.html` | Spanish 503 page for unreadable or corrupt cache data, rendered by the `CacheUnavailable` handler in `app.py` |
| Shared layout | `templates/base.html` | Head, theme bootstrap, header, desktop top bar, mobile tab bar, Powered by Strava footer |
| Leaderboard UI | `templates/index.html` | Totals, freshness/stale warning, podium, rows, metric switch, search, connect section with consent notice, desktop sidebar |
| Challenge UI | `templates/challenge.html` | `/reto`: Christmas-themed challenge state, leader or winner, standings and rules (spec 009) |
| Monthly winner UI | `templates/athlete_of_the_month.html` | Month in progress, featured latest winner, earlier months, upcoming line, distance/elevation switch |
| Styles | `static/css/app.css` | Light/dark design tokens (both dark blocks must match), phone and desktop layouts |
| Browser behavior | `static/js/app.js` | Theme toggle, native share with WhatsApp fallback, pull-to-refresh, metric switch and search (text-only DOM updates) |
| Images | `static/img/` | Community logo (header, home-screen and manifest icon) and Strava's official Connect and Powered by Strava artwork, unmodified |
| Deployment | `.github/workflows/main_bicipasieros.yml` | Test, package, and deploy to the production Web App on every push to `main` |
| Feature specifications | `specs/NNN-short-name/` | SDD artifacts; `001` through `009-christmas-challenge` are complete, so number new features from `010` |
| Tests | `test_app.py` | OAuth state, session cookies, `tokens.json` merge rules, leaderboard view model, page rendering, theme contrast, and deploy packaging |

Runtime flow:

1. `GET /authorize` creates a cryptographically random state value in the Flask session and redirects to Strava.
2. `GET /exchange_token` consumes and validates that state, refuses (400, nothing saved) a grant whose `scope` lacks `activity:read_all` or `activity:read` (function spec 010), exchanges the code, and merges the returned token by athlete ID into `tokens.json`.
3. The Azure Function independently produces `cached_data.json`.
4. `GET /`, `GET /athlete_of_the_month` and `GET /reto` only read `cached_data.json` and render it.

## 4. Baseline product specification

This is the as-is brownfield baseline. New behavior belongs in a numbered feature specification rather than being added informally here.

### US1 — View the annual leaderboard (P1)

As a community member, I want to see current-year outdoor cycling totals so that I can compare participating athletes.

**Why this priority:** This is the application's primary public value and remains useful independently of athlete enrollment or award display.

**Independent test:** Supply a representative cache through a fake storage client, request `/`, and verify the annual fields, timestamp, empty state, and in-browser controls without invoking Strava.

Acceptance scenarios:

1. Given a valid cache, when a visitor opens `/`, then the app displays rank, athlete name, activity count, distance in kilometres, elevation in metres, and the cache timestamp.
2. Given no cache blob, when a visitor opens `/`, then the app renders an empty leaderboard with `N/A` as the update time instead of calculating data or failing.
3. Given a rendered leaderboard, when the visitor searches by name or selects distance/elevation sorting, then the browser filters or reorders the existing rows without mutating server data.

### US2 — Authorize an athlete (P1)

As an athlete, I want to grant read access to my Strava activities so that the synchronization service can include me in the ranking.

**Why this priority:** The ranking cannot gain participants without a secure authorization path.

**Independent test:** Complete the authorization and callback flow with fake Strava and storage clients, then verify redirect parameters, state rejection, and the athlete-ID upsert.

Acceptance scenarios:

1. Given a new authorization, when `/authorize` is requested, then the app stores a fresh state value and redirects to Strava with `read,activity:read_all`, the configured callback URI, and that state.
2. Given a matching unexpired state and authorization code with activity permission granted, when Strava calls `/exchange_token`, then the app exchanges the code, upserts the complete token payload by `athlete.id`, and redirects to `/`. Without activity permission, nothing is exchanged or saved and the existing authorization is kept.
3. Given missing or mismatched state, a declined authorization, or a missing code, then the callback returns HTTP 400 and does not exchange or store tokens.
4. Given an external-service failure, then the callback logs the exception without secret values and returns a generic HTTP 500 response.

### US3 — View completed-month winners (P2)

As a community member, I want to see the Bicipasiero del Mes by distance and by elevation for every calendar month so that completed-month achievements are visible.

**Why this priority:** Monthly recognition is a secondary experience built on an already-published leaderboard cache.

**Independent test:** Supply completed and missing monthly-winner entries in both categories, request the page at fixed dates, and verify the month states, order and photo fallback.

Acceptance scenarios (updated by spec 004):

1. Given cached winners for the current Panama calendar year, when `/athlete_of_the_month` is opened, then the month in progress comes first, completed months follow newest first, and upcoming months are named in one line, so all 12 months are accounted for.
2. Given the Distancia / Altimetría switch, then each completed month shows that category's winner with photo, name and value; without JavaScript both categories are shown.
3. Given a completed month without a winner or without activity, or a snapshot without elevation winners, then the card says so in Spanish (`Sin ganador…`, `Sin actividad este mes.`, `Categoría no disponible.`).
4. Given a winner without a usable photo, then the avatar shows colored initials instead of the published Strava photo (spec 007).

### US4 — Use the leaderboard on mobile (P3)

As a mobile visitor, I want an installable, refreshable, shareable page so that I can use and distribute the ranking easily.

**Why this priority:** Mobile convenience improves engagement but is not required to view or populate the core ranking.

**Independent test:** Open the rendered page at a mobile viewport, validate manifest metadata, trigger refresh, and inspect the generated WhatsApp URL.

Acceptance scenarios:

1. `/manifest.json` returns the Ranking Bicipasieros standalone-app metadata.
2. Pull-to-refresh reloads the page, and the WhatsApp action opens a prefilled share URL.

### Edge cases

- Missing cache is a valid first-run state; malformed JSON or unavailable storage is an operational failure.
- A callback may be replayed, arrive without a session cookie, be declined, or race with another athlete authorization.
- A year boundary changes which `YYYY-MM` keys are displayed without rewriting historic cache data.
- Athlete names may collide or contain characters that do not map cleanly to the current image filename convention.
- Empty rankings and months with no winner must remain understandable on both desktop and mobile.

### Functional requirements

- **FR-001** The web process MUST fail at startup when any required setting is absent: `STRAVA_CLIENT_ID`, `STRAVA_CLIENT_SECRET`, `STRAVA_REDIRECT_URI`, `FLASK_SECRET_KEY`, or `AZURE_STORAGE_CONNECTION_STRING`.
- **FR-002** Error messages MUST name a missing setting but MUST NOT include its value.
- **FR-003** Session cookies MUST be HTTP-only and SameSite Lax; secure cookies MUST default to enabled and MAY be disabled explicitly for local HTTP development.
- **FR-004** OAuth state MUST be unpredictable, stored in the session, compared in constant time, and consumed on the first callback attempt.
- **FR-005** Token exchange MUST use HTTPS, CA verification, bounded connection/read timeouts, and `raise_for_status()` semantics.
- **FR-006** Token writes MUST preserve other athletes and resolve concurrent updates with blob ETags, retrying a bounded number of times.
- **FR-007** `athlete.id`, not athlete name, MUST be the token identity key.
- **FR-008** Page requests MUST NOT call Strava to rebuild leaderboard data.
- **FR-009** A missing cache MUST degrade to the documented empty structure. Unreadable storage, invalid JSON, a non-object root or any malformed ranking row MUST produce the Spanish unavailable page with HTTP 503 and one logged error naming the failure kind, never an empty or partial ranking; malformed monthly winner maps hide only the leaderboard sidebar's winners and make the monthly page unavailable (spec 006).
- **FR-010** Calendar-year selection and month display MUST use `America/Panama`.
- **FR-011** Athlete photos MUST come only from the published Strava `photo_url`; the name-based storage image convention is retired (spec 007).
- **FR-012** The UI MUST remain usable at mobile viewport widths and preserve its Spanish user-facing copy unless localization is explicitly specified.

### Key entities

- **Athlete authorization:** Strava token payload associated with an immutable `athlete.id`; supplies credentials and display-name fields to the Function.
- **Leaderboard snapshot:** Immutable-for-a-page-request projection of annual athlete aggregates plus publication time and monthly winners.
- **Annual leaderboard entry:** Rank, display name, outdoor activity count, kilometres, and elevation metres for one athlete.
- **Monthly winner:** Completed calendar month, athlete identity/name, and winning category value.

### Success criteria

- **SC-001** A visitor can reach the complete annual leaderboard in one page request whenever a valid snapshot exists.
- **SC-002** 100% of callbacks with missing or mismatched state are rejected without a token write.
- **SC-003** Repeated authorization of one athlete leaves exactly one current record for that athlete and preserves every other athlete record.
- **SC-004** Every display request makes zero Strava API calls and zero leaderboard-cache writes.
- **SC-005** A first-run deployment with no cache returns a usable empty leaderboard rather than an error page.
- **SC-006** The monthly page always accounts for all 12 months of the current Panama year: one card per completed or in-progress month, plus the upcoming months in one line.

### Assumptions and dependencies

- The sibling Function is the sole producer of valid leaderboard snapshots.
- Azure Blob Storage is the shared integration boundary; there is no direct app-to-app call.
- Strava supplies `athlete.id`, first/last name, access token, refresh token, and expiry in a successful exchange payload.
- The community logo is served from the app's static files; pages load no images from the storage account (spec 007).

## 5. Shared storage contracts

Defaults use container `tokens`; blob names are configurable and MUST match the Function App.

### `tokens.json` (web writes, Function reads/updates)

The root is a JSON array. A legacy single-object root is accepted on read and normalized to a list on write.

```json
[
  {
    "athlete": {"id": 123, "firstname": "Ada", "lastname": "Rider"},
    "access_token": "secret",
    "refresh_token": "secret",
    "expires_at": 1700000000
  }
]
```

Token blobs contain secrets. They MUST NOT be logged, committed, rendered, returned to clients, or included in fixtures with real values.

Shared rules (strava-app spec 001, bicipasieros-function spec 005); both `AGENTS.md` files MUST keep this list identical:

- A usable athlete ID is an integer (not a boolean) or a non-blank string. Athletes are compared by the string form of the ID; stored ID types are never rewritten.
- Records without a usable athlete ID are opaque to both apps and preserved as equal JSON values on every write.
- A root that is neither an array nor an object, or invalid JSON, fails without a write.
- The web app replaces all of an authorizing athlete's records with the single new record at the first one's position, appends a new athlete at the end, and leaves every other record, including other athletes' duplicates, unchanged. It refuses a Strava payload without a usable athlete ID.
- The Function processes duplicate records for one athlete once, choosing the latest finite numeric `expires_at` (equal expiries keep the first record; conflicting records without comparable expiries fail the batch), and writes only the selected record for each athlete, after which unrecognized records follow the athlete records.
- Both writers use ETag-conditional writes with bounded retries. The Function skips a refreshed token when the stored refresh token changed through reauthorization.

### `cached_data.json` (Function writes, web reads)

```json
{
  "last_updated": "2026-08-26 09:15 AM",
  "data": [
    {"rank": 1, "athlete_id": "123", "name": "Ada Rider", "activities": 42, "distance": 1234.56, "elevation": 9876.5, "photo_url": "https://example.test/ada.jpg"}
  ],
  "monthly_leaders": {
    "2026-01": {"athlete_id": "123", "name": "Ada Rider", "distance": 500.25, "photo_url": "https://example.test/ada.jpg"}
  },
  "elevation_monthly_leaders": {
    "2026-01": {"athlete_id": "123", "name": "Ada Rider", "elevation": 3500.0, "photo_url": null}
  },
  "challenges": [
    {"id": "navidad-2026", "name": "Reto Navideño", "theme": "navidad", "start": "2026-12-01", "end": "2026-12-31",
     "standings": [{"rank": 1, "athlete_id": "123", "name": "Ada Rider", "activities": 9, "distance": 412.3, "elevation": 3100.0, "photo_url": null}]}
  ]
}
```

When every athlete with data in a completed month has already won that category, the Function publishes that month without `athlete_id`, as `{"name": null, "distance": 0}` (or `"elevation": 0`). The leaderboard sidebar shows a missing or null `name` as `Aún no hay ganador`; the monthly page uses the spec 004 state copy (`Sin ganador…`).

Profile photos (strava-app spec 003, bicipasieros-function spec 006): each `data` row also carries `athlete_id` (string) and `photo_url` (an absolute `https://` URL or `null`), and each monthly winner entry that has an `athlete_id` (both categories) carries `photo_url`. Readers MUST treat these fields as optional, because snapshots published before these specs lack them, and MUST fall back to colored initials when a URL is missing or fails to load (strava-app spec 007 removed the community storage photos). `photo_url` is never Strava's default placeholder picture.

Tie-breaking (strava-app spec 005, bicipasieros-function spec 007); both `AGENTS.md` files MUST keep this paragraph identical: totals are compared as the page shows them, rounded half-up to 0.1 km and 1 m. The annual ranking orders athletes by distance, then elevation (both descending), then name ignoring accents and case, then athlete ID (numeric IDs in numeric order). Athletes with equal distance and elevation share a `rank`, and the next rank is skipped (1, 2, 2, 4), so `rank` may repeat. A monthly winner is chosen, after the one-win-per-category-per-year rule, by the category total, then the other category's total that month, then name, then athlete ID. The web Altimetría view applies the same rule with elevation first.

Final winners (bicipasieros-function spec 008); both `AGENTS.md` files MUST keep this paragraph identical: a completed month's distance and elevation winners become final 7 days after the month ends (Panama time) and never change afterwards, even if activities change or the winner leaves. Until then they are recalculated on every run. A final winner who has revoked access keeps `athlete_id`, name and value, with `photo_url` null, and still counts toward the one-win-per-category rule. Final months stay published even when no remaining athlete has activity in them.

Challenges (bicipasieros-function spec 012, strava-app spec 009); both `AGENTS.md` files MUST keep this paragraph identical: `challenges` is a list (possibly empty; absent in older snapshots) of fixed-date distance challenges, each `{"id", "name", "theme", "start", "end", "standings"}` with inclusive `YYYY-MM-DD` Panama dates inside one calendar year. A challenge is published from 30 days before its start until 31 days after its end. `standings` rows have `rank`, `athlete_id`, `name`, `activities`, `distance` (km), `elevation` (m) and `photo_url`, for athletes with at least one outdoor ride whose local start date is a challenge day, ranked by the annual tie rule. Standings are live while the challenge runs; after its last day they are those of the last complete run on or before that day and never change. The web app works out upcoming, running or finished from today's Panama date.

A malformed `challenges` value hides the leaderboard banner and menu link and makes `/reto` unavailable (spec 009).

`data.distance` and monthly distance are kilometres; elevation values are metres. Month keys are `YYYY-MM`. The current month and months with no activity are absent. The monthly page shows both `monthly_leaders` and `elevation_monthly_leaders` (spec 004); the leaderboard sidebar shows distance winners.

## 6. Spec-Driven Development workflow

Use the spec-kit sequence for every behavioral change:

1. **Constitution** — treat the principles in this file as gates. If the repository later adds `.specify/memory/constitution.md`, it becomes the dedicated governing artifact and MUST remain consistent with this file.
2. **Specify** — create `specs/NNN-short-name/spec.md`. State user value and observable behavior, not implementation. Include prioritized independently testable user stories, Given/When/Then acceptance scenarios, edge cases, numbered `FR-###` requirements, and measurable technology-neutral `SC-###` criteria.
3. **Clarify** — mark unknowns explicitly and resolve consequential ambiguity before planning. Do not guess security, data-retention, ranking, tie-breaking, or cross-app contract policy.
4. **Plan** — create `plan.md` with technical context, constitution checks, repository touchpoints, testing strategy, and migration/rollback implications. Add `research.md`, `data-model.md`, `contracts/`, and `quickstart.md` only when the feature needs them.
5. **Tasks** — create `tasks.md`, ordered by user story. Use exact paths and strict entries such as `- [ ] T001 [P] [US1] Add cache-schema fixture in test_app.py`. Setup/foundational/polish tasks omit the story label; `[P]` means genuinely parallel work in separate files.
6. **Analyze** — check coverage and consistency among spec, plan, tasks, this baseline, and the sibling Function contract before implementation.
7. **Implement** — work in task order, preserve independent story testability, and update task checkboxes only after verification.
8. **Converge** — compare the implemented state with requirements and acceptance criteria; append traceable remediation tasks for any gaps.

Never place detailed algorithms in `spec.md`. Put implementation decisions in `plan.md` or supporting design artifacts. Never use a README or an issue as a substitute for the feature spec.

## 7. Engineering principles and gates

- **Cache-only reads:** The frontend MUST remain decoupled from Strava activity synchronization.
- **Secure by default:** Preserve OAuth state validation, hardened cookies, TLS verification, bounded timeouts, generic client errors, and secret hygiene.
- **Contract stability:** Shared blob schemas, units, identities, and names require coordinated specs and compatibility consideration.
- **Concurrency safety:** Token upserts MUST not lose a simultaneous authorization or a Function token refresh.
- **Smallest viable design:** Prefer direct Flask/Jinja/Python changes over new layers unless the plan records a demonstrated need.
- **Testable stories:** Each user story MUST have an independent acceptance path; changed behavior MUST receive tests.
- **Operational visibility:** Do not turn storage corruption, authentication failures, or upstream errors into plausible but stale success.

Before implementation, the plan MUST answer:

- Does this change affect the Function App or a blob contract?
- Could it expose or overwrite credentials?
- Does it introduce a web-request dependency on Strava?
- Are migration, backward compatibility, and rollback needed?
- Which acceptance scenario proves the user-visible outcome?

## 8. Local development and verification

Use Python 3.12 (the CI version) with dependencies from `requirements.txt`. The project reads process environment variables and does not automatically load `.env` files. `test_app.py` sets its own placeholder settings, so tests run without exporting anything; `python app.py` needs real settings.

```bash
python -m pip install -r requirements.txt
python -m unittest test_app -v
python app.py
```

Use placeholder values based on `.env.example`; never commit `.env` or real credentials. Set `SESSION_COOKIE_SECURE=false` only for an intentional local HTTP callback. Production serving uses Gunicorn.

**Every push to `main` runs the tests and deploys to the production Web App.** Do not push to `main` until the change is complete; coordinated contract changes MUST be deployed in an order that keeps the currently deployed Function working.

For a cross-repository change, run both suites. The Function's tests need placeholder settings; see `../bicipasieros-function/AGENTS.md` §8.

For changes beyond OAuth, extend tests to cover display fallback, cache parsing, token merge races, and template-visible behavior as appropriate. Mock Strava and Azure in unit tests; tests MUST NOT require production accounts or mutate live blobs.

### Dependencies

`requirements-direct.txt` lists the direct dependencies. `requirements.txt` is a generated lock that pins every installed package, including indirect ones, with SHA-256 hashes, so CI and Azure install exactly the tested versions and pip rejects any package whose hash does not match (spec 008). Never edit the lock by hand. To change a dependency, edit `requirements-direct.txt` and regenerate:

```bash
uv pip compile requirements-direct.txt --universal --python-version 3.10 --generate-hashes -o requirements.txt
```

The lock is valid for Python 3.10–3.13 (the Web App's Azure runtime version is not visible to CI). Dependabot (`.github/dependabot.yml`) opens one grouped pull request per month for Python packages and GitHub Actions; pull requests run the tests without deploying, and merging to `main` deploys. If Dependabot cannot update the `uv`-generated lock, regenerate it with the command above, or switch the lock to `pip-compile`, which Dependabot supports.

## 9. Known policy questions

These are not permission to change behavior. Resolve them through `clarify` when a feature touches them:

Resolved: the hard-coded image address. The operator chose to drop the storage photos and serve the logo from the app (spec 007, 2026-09-30).

Resolved: public display consent (Strava API Agreement §2.3). New athletes consent through the notice beside the connect button (specs 002–003), and the operator confirmed on 2026-09-30 that athletes who connected earlier have already consented.

## 10. Definition of done

A change is complete only when:

- every in-scope `FR-###`, `SC-###`, and acceptance scenario maps to completed tasks and evidence;
- relevant automated tests pass and no test accesses live Strava or Azure resources;
- shared contract changes are implemented and verified in both apps;
- configuration and operational changes are reflected in `.env.example` and `README.md`;
- logs and diffs contain no secrets;
- spec, plan, tasks, code, and documentation describe the same behavior.
