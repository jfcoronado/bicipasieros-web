# Plan: Christmas challenge page

## Design

- `leaderboard_view.py`: `check_challenges` validates the optional `challenges`
  field; `build_challenge` derives state, days, date labels, totals and rows (same
  avatar and bar helpers as the leaderboard); `current_challenge` picks a running
  challenge, else upcoming, else finished.
- `app.py`: `GET /reto` renders `templates/challenge.html`; `/` adds the banner.
  Both pages and the monthly page pass `challenge_nav` to `base.html` for the menu
  link (the tab bar grows to four items).
- `static/css/app.css`: new `--xmas-*` tokens in the light and both dark blocks,
  and a token-only challenge section. Snow and lights animate only without
  `prefers-reduced-motion`.
- No new runtime files, so the deploy workflow is unchanged.

## Gates

- Function and contract: reads the new optional `challenges` field (function spec
  012). Older snapshots without it render as before.
- Credentials: untouched. Strava: no web-request calls.
- Rollback: revert; the Function's extra field is then ignored.
