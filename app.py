import hmac
import secrets
from datetime import datetime, timezone
from urllib.parse import quote, urlencode

from flask import Flask, jsonify, redirect, render_template, request, session, url_for

from leaderboard_view import (
    CacheUnavailable, build_leaderboard, check_challenges, check_monthly,
    check_ranking, current_challenge, format_number,
)
from utils import load_cached_data, get_access_token, save_tokens
from athlete_of_the_month import athlete_bp  # Import the Blueprint
from config import (
    FLASK_SECRET_KEY,
    SESSION_COOKIE_SECURE,
    STRAVA_CLIENT_ID,
    STRAVA_REDIRECT_URI,
)

# Initialize Flask application
app = Flask(__name__)
app.config.update(
    SECRET_KEY=FLASK_SECRET_KEY,
    SESSION_COOKIE_SECURE=SESSION_COOKIE_SECURE,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)
app.register_blueprint(athlete_bp)  # Register the athlete blueprint
app.add_template_filter(format_number, "number")

SHARE_TEXT = "¡Chequea el Ranking de Bicipasieros! 🚴‍♂️💨"


@app.context_processor
def layout_context():
    """Values the shared layout needs on every page."""
    return {
        "logo_url": url_for('static', filename='img/logo.jpg'),
        "active_page": request.endpoint,
        "share_text": SHARE_TEXT,
        "whatsapp_url": "https://wa.me/?text=" + quote(f"{SHARE_TEXT} {request.url}"),
    }

@app.errorhandler(CacheUnavailable)
def cache_unavailable(error):
    # The kind is fixed text; cache contents are never logged (spec 006).
    app.logger.error("Leaderboard cache unavailable: %s", error.kind)
    return render_template('unavailable.html'), 503


@app.route('/manifest.json')
def manifest():
    return jsonify({
        "name": "Ranking Bicipasieros",
        "short_name": "Bicipasieros",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#f6f3ef",
        "theme_color": "#f6f3ef",
        "icons": [
            {
                "src": url_for('static', filename='img/logo.jpg'),
                "sizes": "279x227",
                "type": "image/jpeg"
            }
        ]
    })

@app.route('/')
def home():
    # Load cached data to display athlete rankings
    cached_data = load_cached_data()
    check_ranking(cached_data)
    # Malformed monthly winners hide only the sidebar; the ranking stays up.
    winners_problem = check_monthly(cached_data)
    if winners_problem:
        app.logger.error("Leaderboard cache unavailable: %s", winners_problem)
        cached_data = {key: value for key, value in cached_data.items()
                       if key not in ("monthly_leaders", "elevation_monthly_leaders")}

    now = datetime.now(timezone.utc)
    # Malformed challenges hide only the challenge banner (web spec 009).
    challenge_problem = check_challenges(cached_data)
    if challenge_problem:
        app.logger.error("Leaderboard cache unavailable: %s", challenge_problem)
    challenge = None if challenge_problem else current_challenge(cached_data, now)

    leaderboard = build_leaderboard(cached_data, now)
    return render_template('index.html', winners_unavailable=bool(winners_problem),
                           challenge=challenge, challenge_nav=challenge, **leaderboard)


@app.route('/reto')
def challenge_page():
    """The featured distance challenge, such as the Reto Navideño (web spec 009)."""
    cached_data = load_cached_data()
    check_ranking(cached_data)
    problem = check_challenges(cached_data)
    if problem:
        raise CacheUnavailable(problem)
    challenge = current_challenge(cached_data, datetime.now(timezone.utc))
    last_updated = cached_data.get("last_updated")
    return render_template(
        'challenge.html', challenge=challenge, challenge_nav=challenge,
        last_updated=last_updated if isinstance(last_updated, str) else "N/A",
    )

@app.route('/authorize')
def authorize():
    # Redirect user to Strava authorization page
    oauth_state = secrets.token_urlsafe(32)
    session["strava_oauth_state"] = oauth_state
    query = urlencode({
        'client_id': STRAVA_CLIENT_ID,
        'response_type': 'code',
        'redirect_uri': STRAVA_REDIRECT_URI,
        'approval_prompt': 'force',
        'scope': 'read,activity:read_all',
        'state': oauth_state,
    })
    auth_url = f"https://www.strava.com/oauth/authorize?{query}"
    return redirect(auth_url)

@app.route('/exchange_token')
def exchange_token():
    # Handle token exchange after user authorization
    expected_state = session.pop("strava_oauth_state", None)
    received_state = request.args.get("state")
    if (
        not expected_state
        or not received_state
        or not hmac.compare_digest(expected_state, received_state)
    ):
        return "Invalid or expired authorization state.", 400

    if request.args.get("error"):
        return "Strava authorization was declined.", 400

    code = request.args.get('code')
    if not code:
        return "Authorization code is missing.", 400

    # Without activity access the Function cannot read rides, so a token like this
    # must never replace a working one (function spec 010).
    granted = set(request.args.get('scope', '').split(','))
    if not granted & {'activity:read_all', 'activity:read'}:
        return (
            "Para aparecer en el ranking debes permitir el acceso a tus actividades "
            "en Strava. Vuelve a conectar y deja marcada esa casilla.",
            400,
        )

    try:
        token_data = get_access_token(code)
        save_tokens(token_data)
        return redirect('/')  # Redirect to main app after authorization
    except Exception:
        app.logger.exception("Error exchanging Strava authorization code")
        return "Unable to complete Strava authorization.", 500

if __name__ == '__main__':
    # Run the Flask application
    app.run(host='0.0.0.0', port=8000)
