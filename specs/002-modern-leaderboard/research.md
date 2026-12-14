# Research: Strava branding and data-display rules

Researched 2026-09-30 for T001 from Strava's API Brand Guidelines
(https://developers.strava.com/guidelines/) and API Agreement
(https://www.strava.com/legal/api). Re-check both before later releases; they change.

## Connect button (FR-010)

- Use Strava's official "Connect with Strava" button, orange or white, unmodified.
  Source: `https://developers.strava.com/downloads/1.1-Connect-with-Strava-Buttons.zip`.
- Official size is 48 px tall at 1x (96 px at 2x). The SVGs are 237×48.
- The button must link to Strava's OAuth authorize URL. Our `/authorize` route
  redirects there immediately, which satisfies this.
- The guidelines say nothing about translating the button, so it stays in English as
  supplied. The surrounding copy stays Spanish ("¿Aún no apareces en el ranking?").
- Decision: the text buttons in the mockup ("Conectar con Strava") become the
  official button image. Orange on light theme; white on dark theme.

Saved as `static/img/strava-connect-orange.svg` and `static/img/strava-connect-white.svg`
(checked: no scripts or external references).

## Attribution

- The "Powered by Strava" and "Compatible with Strava" logos come in orange, white
  and black, horizontal and stacked. Source:
  `https://developers.strava.com/downloads/1.2-Strava-API-Logos.zip`.
- They must be clearly separate from our branding and never more prominent than
  the app name or logo. Logos must not be modified, animated, used as an app icon,
  or suggest that Strava developed or sponsors the app.
- The word "Strava" may be used only factually, no larger than surrounding text,
  and never in the app's name.
- Decision: show the horizontal "Powered by Strava" logo in the page footer, black
  on light theme and white on dark, smaller than the Bicipasieros header.

Saved as `static/img/strava-powered-black.svg` and `static/img/strava-powered-white.svg`.

## Brand color

The guidelines give Strava orange as `#FC5200` and do not address apps using a
similar orange as their own color. The app already uses `#fc4c02`; keeping it does
not use Strava's logo or name, so it is not affected by the logo rules.

## Data display (API Agreement §2.3) — open issue for the operator

The agreement says: "Strava Data provided by a specific user can only be displayed
or disclosed in your Developer Application to that user", and its summary adds that
developers must not share a user's data "with other users … without explicit
consent".

The public leaderboard shows each athlete's name and totals to everyone. That is
existing behavior, not introduced by this feature, but this feature makes the page
more visible (sharing, connect call to action). This is a compliance question, not
a design one; see the operator decision recorded in `spec.md` Clarifications.
