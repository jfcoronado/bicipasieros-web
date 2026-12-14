from datetime import datetime, timezone

from flask import Blueprint, current_app, render_template

from leaderboard_view import (
    CacheUnavailable, build_monthly, check_challenges, check_monthly, check_ranking,
    current_challenge,
)
from utils import load_cached_data

athlete_bp = Blueprint('athlete_of_month', __name__)


@athlete_bp.route('/athlete_of_the_month')
def athlete_of_month():
    # Month states are computed in Panama time inside build_monthly.
    cached_data = load_cached_data()
    check_ranking(cached_data)
    problem = check_monthly(cached_data)
    if problem:
        raise CacheUnavailable(problem)
    now = datetime.now(timezone.utc)
    monthly = build_monthly(cached_data, now)
    # A malformed challenge only hides its menu link here (web spec 009).
    challenge_problem = check_challenges(cached_data)
    if challenge_problem:
        current_app.logger.error("Leaderboard cache unavailable: %s", challenge_problem)
    challenge_nav = None if challenge_problem else current_challenge(cached_data, now)
    return render_template('athlete_of_the_month.html', challenge_nav=challenge_nav, **monthly)
