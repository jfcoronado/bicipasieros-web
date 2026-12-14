# Ranking Bicipasieros

> Public copy of a private repository (`strava-app`), published with a fresh history. The companion repository is [bicipasieros-sync](https://github.com/jfcoronado/bicipasieros-sync); older docs and specs refer to the two by their original names, `strava-app` and `bicipasieros-function`.

Ranking Bicipasieros is a Spanish-language Flask web application that presents Strava activity data as a cycling leaderboard for the Bicipasieros community. Athletes authorize the application through Strava OAuth, while a separate timer-triggered Azure Function retrieves their outdoor rides and calculates total distance, number of activities, accumulated elevation, and monthly winners.

The processed leaderboard is stored as cached JSON in Azure Blob Storage so that page views do not repeatedly call the Strava API. The responsive interface can be installed as a progressive web app (PWA) and is designed for both desktop and mobile use.

## Features

- Current-year athlete ranking based on total outdoor cycling distance, with a top-3 podium
- Activity count, distance in kilometers, and elevation gain in meters, with a bar comparing each athlete to the leader
- Community totals and a freshness line that warns ("Datos con retraso") when the data is more than 3 hours old
- Accent-insensitive athlete search and sorting by distance or elevation; ties are ordered by the other metric, then name, and fully equal athletes share a position (1, 2, 2, 4)
- Light and dark themes that follow the device, with a remembered manual toggle
- Strava OAuth authorization in the Web App and automatic token refresh in the Azure Function
- Token and leaderboard persistence in Azure Blob Storage
- “Bicipasiero del Mes” page with distance and elevation winners (switch), the month in progress, the latest winner featured, earlier months newest first, and the upcoming months in one line
- “Reto Navideño” page (`/reto`) with a Christmas theme: the bicipasiero with the most outdoor kilometres from 1 to 31 December 2026 (Panama time) wins; announced with a banner on the leaderboard and a menu link from 30 days before it starts until 31 days after it ends
- Phone layout with a bottom tab bar and desktop layout with a top bar and Bicipasiero del Mes sidebar
- Pull-to-refresh, PWA manifest, and sharing through the phone's share sheet with a WhatsApp fallback
- Official Connect with Strava button with a public-ranking consent notice covering name, profile photo and totals, and Powered by Strava attribution
- Timestamps displayed using the `America/Panama` time zone

## Application flow

1. An athlete visits `/authorize` and grants access to their Strava activities.
2. Strava redirects to `/exchange_token`, where the application exchanges the authorization code and saves the athlete's tokens.
3. The separate `bicipasieros-function` Azure Function runs hourly, loads every authorized athlete, refreshes expired tokens, and fetches the current year's Strava activities.
4. Only outdoor activities whose type is `Ride` are included in the totals.
5. The Function calculates annual rankings and completed-month winners, then saves the cache to Azure Blob Storage.
6. The Flask Web App only reads that cache; it never calls Strava to rebuild leaderboard data during a page request.

## Routes

| Route | Purpose |
| --- | --- |
| `/` | Displays the cached annual leaderboard. |
| `/authorize` | Starts the Strava OAuth flow. |
| `/exchange_token` | Handles the Strava OAuth callback. |
| `/athlete_of_the_month` | Displays monthly winners for the current year. |
| `/reto` | Displays the current distance challenge (Reto Navideño) and its standings. |
| `/manifest.json` | Provides the PWA manifest. |

## Technology stack

- Python and Flask
- Strava API and OAuth
- Azure Blob Storage
- Jinja templates, HTML, CSS, and JavaScript
- Gunicorn for production serving

## Architecture

The system is deployed as two applications that share an Azure Blob Storage container:

- **Azure Web App (`strava-app`):** handles Strava authorization, stores newly issued athlete tokens, and renders the cached leaderboard.
- **Azure Function (`bicipasieros-function`):** runs on an hourly timer, refreshes athlete tokens, incrementally fetches activities, calculates rankings and unique completed-month winners, and writes `cached_data.json`.

If the cache does not exist yet, the Web App displays an empty leaderboard until the Azure Function successfully creates it. If the cache cannot be read or is malformed, both pages show a Spanish "ranking not available" page with HTTP 503 and the app logs one error naming the problem (for example `Leaderboard cache unavailable: invalid structure: data[3].distance`), so corrupt data is never shown as a ranking. The Web App does not start its own synchronization process.

## Running locally

1. Create and activate a virtual environment.
2. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Export the required environment variables listed in `.env.example`. The application fails at startup with the name of any missing setting, without exposing its value.
4. Start the development server:

   ```bash
   python app.py
   ```

5. Open `http://localhost:8000` in a browser.

For a local OAuth callback over plain HTTP:

- set `SESSION_COOKIE_SECURE=false`;
- set `STRAVA_REDIRECT_URI=http://localhost:8000/exchange_token`;
- set **Authorization Callback Domain** to `localhost` in the Strava API application settings (https://www.strava.com/settings/api). Strava rejects redirect URIs whose domain does not match it, so switch it back to the production domain afterwards.

Keep the default `SESSION_COOKIE_SECURE=true` in Azure so the OAuth session cookie is only sent over HTTPS.

## Frontend structure

Pages extend `templates/base.html` and share `static/css/app.css` and `static/js/app.js`; there is no build step. The server renders the complete page, and JavaScript only adds sorting, search, theme switching and native sharing. `leaderboard_view.py` derives the display values (totals, initials, bars, freshness) from the cached snapshot. Strava's button and attribution artwork in `static/img/` must stay unmodified (see `specs/002-modern-leaderboard/research.md`).

## Dependencies

Dependencies are locked with hashes in `requirements.txt`, generated from `requirements-direct.txt`. See `AGENTS.md` §8 for the update command and the monthly Dependabot pull requests.

## Running tests

```bash
python -m unittest test_app -v
```

The tests set placeholder settings themselves and mock Strava and Azure, so they need no credentials and never touch live data. CI uses Python 3.12.

## Deployment

The GitHub Actions workflow `.github/workflows/main_bicipasieros.yml` runs on every push to `main`. It runs the tests, packages `app.py`, `athlete_of_the_month.py`, `config.py`, `utils.py`, `leaderboard_view.py`, `requirements.txt`, `templates/`, and `static/`, and deploys the package to the `bicipasieros` Azure Web App (Production slot). A push to `main` is a production release. New files the app needs at runtime must also be added to the workflow's zip step. A test in `test_app.py` fails when a runtime Python file is missing from it.

## Azure Web App configuration

In the Azure portal, open the Web App and go to **Settings → Environment variables → App settings**. Add these required settings and apply the changes:

| Setting | Value |
| --- | --- |
| `STRAVA_CLIENT_ID` | Strava API application client ID |
| `STRAVA_CLIENT_SECRET` | Strava API application client secret |
| `STRAVA_REDIRECT_URI` | `https://<app-name>.azurewebsites.net/exchange_token` |
| `FLASK_SECRET_KEY` | Long random value used to protect the OAuth session and state |
| `AZURE_STORAGE_CONNECTION_STRING` | Connection string for the Blob Storage account |

The storage container and blob names can be overridden with the optional settings shown in `.env.example`. App settings are exposed to the Python process as environment variables, and saving them restarts the Web App.

For stronger production secret management, store `STRAVA_CLIENT_SECRET` and the storage connection string in Azure Key Vault and use Key Vault references as their App Setting values. Do not place secrets directly in source files or deployment configuration committed to Git.


## Data requirements

The Azure Function writes `data`, `last_updated`, `monthly_leaders`, `elevation_monthly_leaders`, and `challenges` to the cache. Monthly leaders are keyed as `YYYY-MM`; the current month is omitted until it is complete, and an athlete cannot win more than one month in the same winner category. A month where every active athlete has already won is published with a `null` name and shown as "Aún no hay ganador". The page currently shows only distance winners.

Avatars on both pages show the athlete's Strava profile photo, published by the Azure Function and refreshed about once a day. If there is none or it fails to load, they show colored initials. The community logo is served from `static/img/logo.jpg`; the pages load no images from the storage account.

The full shared blob contracts (`tokens.json` and `cached_data.json`) are specified in `AGENTS.md` §5. The Function's source is in the sibling repository `bicipasieros-function`.
