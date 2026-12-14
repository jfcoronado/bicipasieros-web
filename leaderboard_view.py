"""Display-only view model for the leaderboard pages.

Everything here is derived from one cached snapshot; nothing is written back.
"""

from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

PANAMA_TZ = ZoneInfo("America/Panama")
SNAPSHOT_TIME_FORMAT = "%Y-%m-%d %I:%M %p"
STALE_AFTER = timedelta(hours=3)
MIN_BAR_PERCENT = 3
AVATAR_TONES = 5

SPANISH_MONTHS = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]
SPANISH_MONTH_ABBREVIATIONS = [
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sep", "oct", "nov", "dic",
]


class CacheUnavailable(Exception):
    """The leaderboard cache cannot be used; `kind` is a fixed, content-free reason."""

    def __init__(self, kind):
        super().__init__(kind)
        self.kind = kind


def check_ranking(snapshot):
    """Raise CacheUnavailable unless the ranking part of the snapshot is usable.

    Absent fields keep their documented defaults; present fields of the wrong
    type make the whole ranking invalid, so no athlete is silently dropped.
    """
    if not isinstance(snapshot, dict):
        raise CacheUnavailable("invalid structure: root")
    if "data" not in snapshot:
        return
    rows = snapshot["data"]
    if not isinstance(rows, list):
        raise CacheUnavailable("invalid structure: data")
    for index, row in enumerate(rows):
        where = f"data[{index}]"
        if not isinstance(row, dict):
            raise CacheUnavailable(f"invalid structure: {where}")
        name = row.get("name")
        if not isinstance(name, str) or not name.strip():
            raise CacheUnavailable(f"invalid structure: {where}.name")
        for field in ("activities", "distance", "elevation"):
            if field in row and not _is_number(row[field]):
                raise CacheUnavailable(f"invalid structure: {where}.{field}")
        if "rank" in row and type(row["rank"]) is not int:
            raise CacheUnavailable(f"invalid structure: {where}.rank")


def check_monthly(snapshot):
    """Return None if the monthly winner maps are usable, else the failure kind."""
    for map_name in ("monthly_leaders", "elevation_monthly_leaders"):
        if map_name not in snapshot:
            continue
        leaders = snapshot[map_name]
        if not isinstance(leaders, dict):
            return f"invalid structure: {map_name}"
        for month, entry in leaders.items():
            if not isinstance(entry, dict):
                return f"invalid structure: {map_name}[{month}]"
            if entry.get("name") is not None and not isinstance(entry.get("name"), str):
                return f"invalid structure: {map_name}[{month}].name"
    return None


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def strava_photo_url(value):
    """Accept only absolute https URLs published by the Function."""
    if isinstance(value, str) and value.startswith("https://"):
        return value
    return None


def format_number(value, decimals=0):
    """Format with Panama's conventions: comma thousands, period decimals.

    Rounds half-up from the value's decimal form, like the browser's
    Intl.NumberFormat, so server and browser show the same digits and ties are
    judged on what visitors see (spec 005).
    """
    rounded = Decimal(str(_number(value))).quantize(
        Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP
    )
    return f"{rounded:,.{decimals}f}"


def initials(name):
    words = name.split()
    if not words:
        return "?"
    letters = [words[0][0]] + ([words[-1][0]] if len(words) > 1 else [])
    if all(letter.isalpha() for letter in letters):
        return "".join(letters).upper()
    return "".join(name.split())[:2].upper()


def avatar_tone(name):
    # A stable choice across processes, unlike the built-in hash().
    return sum(name.encode("utf-8")) % AVATAR_TONES


def build_leaderboard(snapshot, now):
    if not isinstance(snapshot, dict):
        snapshot = {}
    rows = snapshot.get("data") or []
    athletes = [_athlete(row, index) for index, row in enumerate(rows)]
    _add_bar_percentages(athletes)
    return {
        "athletes": athletes,
        "totals": {
            "distance": sum(a["distance"] for a in athletes),
            "activities": sum(a["activities"] for a in athletes),
            "elevation": sum(a["elevation"] for a in athletes),
            "athletes": len(athletes),
        },
        "freshness": freshness(snapshot.get("last_updated", "N/A"), now),
        "recent_winners": recent_winners(snapshot.get("monthly_leaders") or {}, now),
        "season": now.astimezone(PANAMA_TZ).year,
    }


def freshness(last_updated, now):
    display = last_updated if isinstance(last_updated, str) else "N/A"
    result = {"display": display, "label": display, "relative": None, "stale": False}
    try:
        updated = datetime.strptime(display, SNAPSHOT_TIME_FORMAT).replace(
            tzinfo=PANAMA_TZ
        )
    except ValueError:
        return result
    age = max(now - updated, timedelta(0))
    hour = updated.hour % 12 or 12
    result.update(
        label=(
            f"{updated.day} {SPANISH_MONTH_ABBREVIATIONS[updated.month - 1]}, "
            f"{hour}:{updated.minute:02d} {'a. m.' if updated.hour < 12 else 'p. m.'}"
        ),
        relative=_relative_age(age),
        stale=age > STALE_AFTER,
    )
    return result


def recent_winners(monthly_leaders, now, count=4):
    """The latest completed months of the current Panama year, newest first."""
    today = now.astimezone(PANAMA_TZ)
    months = []
    for month in range(today.month - 1, 0, -1):
        if len(months) == count:
            break
        leader = monthly_leaders.get(f"{today.year}-{month:02d}")
        name = leader.get("name") if isinstance(leader, dict) else None
        entry = {"month_name": SPANISH_MONTHS[month - 1], "year": today.year,
                 "has_winner": bool(name)}
        if name:
            entry.update(
                name=name,
                distance=_number(leader.get("distance")),
                initials=initials(name),
                tone=avatar_tone(name),
                strava_photo_url=strava_photo_url(leader.get("photo_url")),
            )
        months.append(entry)
    return months


MONTHLY_CATEGORIES = {
    "distance": ("monthly_leaders", "km", 1),
    "elevation": ("elevation_monthly_leaders", "m", 0),
}


def build_monthly(snapshot, now):
    """Month states for the Bicipasiero del Mes page, newest first."""
    if not isinstance(snapshot, dict):
        snapshot = {}
    today = now.astimezone(PANAMA_TZ)
    completed = [
        {
            "month_name": SPANISH_MONTHS[month - 1],
            **{
                category: _monthly_entry(snapshot, category, f"{today.year}-{month:02d}")
                for category in MONTHLY_CATEGORIES
            },
        }
        for month in range(today.month - 1, 0, -1)
    ]
    upcoming = [name.lower() for name in SPANISH_MONTHS[today.month:]]
    last_updated = snapshot.get("last_updated")
    return {
        "year": today.year,
        "in_progress": SPANISH_MONTHS[today.month - 1],
        "completed": completed,
        "featured": completed[0] if completed else None,
        "earlier": completed[1:],
        "upcoming": _spanish_list(upcoming),
        "upcoming_count": len(upcoming),
        "last_updated": last_updated if isinstance(last_updated, str) else "N/A",
    }


def _monthly_entry(snapshot, category, key):
    map_name, unit, decimals = MONTHLY_CATEGORIES[category]
    leaders = snapshot.get(map_name)
    if not isinstance(leaders, dict):
        return {"state": "unavailable"}
    leader = leaders.get(key)
    if not isinstance(leader, dict):
        return {"state": "no_activity"}
    name = leader.get("name")
    if not name:
        return {"state": "no_winner"}
    return {
        "state": "winner",
        "name": name,
        "value": format_number(leader.get(category), decimals),
        "unit": unit,
        "initials": initials(name),
        "tone": avatar_tone(name),
        "strava_photo_url": strava_photo_url(leader.get("photo_url")),
    }


def _spanish_list(items):
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + " y " + items[-1]


def _athlete(row, index):
    row = row if isinstance(row, dict) else {}
    name = str(row.get("name") or "")
    rank = row.get("rank")
    athlete_id = row.get("athlete_id")
    return {
        "rank": rank if type(rank) is int else index + 1,
        "athlete_id": str(athlete_id) if athlete_id is not None else None,
        "name": name,
        "activities": int(_number(row.get("activities"))),
        "distance": _number(row.get("distance")),
        "elevation": _number(row.get("elevation")),
        "initials": initials(name),
        "tone": avatar_tone(name),
        "strava_photo_url": strava_photo_url(row.get("photo_url")),
    }


def _add_bar_percentages(athletes):
    for metric in ("distance", "elevation"):
        leader = max((a[metric] for a in athletes), default=0)
        for athlete in athletes:
            share = athlete[metric] / leader * 100 if leader > 0 else 0
            athlete[f"pct_{metric}"] = max(MIN_BAR_PERCENT, round(share))


def _relative_age(age):
    minutes = int(age.total_seconds() // 60)
    if minutes < 1:
        return "hace un momento"
    if minutes < 60:
        return f"hace {minutes} min"
    hours = minutes // 60
    if hours < 24:
        return f"hace {hours} h"
    days = hours // 24
    return f"hace {days} día" if days == 1 else f"hace {days} días"


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    return value


# Fixed-date challenges (function spec 012, web spec 009). The Function
# publishes each challenge with its Panama dates and ranked standings; the page
# works out from today's Panama date whether it is upcoming, running or over.
CHALLENGE_THEMES = ("navidad",)


def check_challenges(snapshot):
    """Return None if the published challenges are usable, else the failure kind."""
    if "challenges" not in snapshot:
        return None
    challenges = snapshot["challenges"]
    if not isinstance(challenges, list):
        return "invalid structure: challenges"
    for index, challenge in enumerate(challenges):
        where = f"challenges[{index}]"
        if not isinstance(challenge, dict):
            return f"invalid structure: {where}"
        for field in ("id", "name"):
            value = challenge.get(field)
            if not isinstance(value, str) or not value.strip():
                return f"invalid structure: {where}.{field}"
        try:
            start = date.fromisoformat(challenge.get("start"))
            end = date.fromisoformat(challenge.get("end"))
        except (TypeError, ValueError):
            return f"invalid structure: {where}.dates"
        if end < start:
            return f"invalid structure: {where}.dates"
        standings = challenge.get("standings", [])
        if not isinstance(standings, list):
            return f"invalid structure: {where}.standings"
        for position, row in enumerate(standings):
            row_where = f"{where}.standings[{position}]"
            if not isinstance(row, dict):
                return f"invalid structure: {row_where}"
            name = row.get("name")
            if not isinstance(name, str) or not name.strip():
                return f"invalid structure: {row_where}.name"
            for field in ("activities", "distance", "elevation"):
                if field in row and not _is_number(row[field]):
                    return f"invalid structure: {row_where}.{field}"
            if "rank" in row and type(row["rank"]) is not int:
                return f"invalid structure: {row_where}.rank"
    return None


def _date_label(day):
    return f"{day.day} {SPANISH_MONTH_ABBREVIATIONS[day.month - 1]}"


def build_challenge(challenge, now):
    """View model of one published challenge on Panama date `now`."""
    today = now.astimezone(PANAMA_TZ).date()
    start = date.fromisoformat(challenge["start"])
    end = date.fromisoformat(challenge["end"])
    if today < start:
        status, days = "upcoming", (start - today).days
    elif today <= end:
        status, days = "active", (end - today).days + 1
    else:
        status, days = "finished", 0
    athletes = [_athlete(row, index) for index, row in enumerate(challenge.get("standings") or [])]
    _add_bar_percentages(athletes)
    theme = challenge.get("theme")
    return {
        "id": challenge["id"],
        "name": challenge["name"],
        "theme": theme if theme in CHALLENGE_THEMES else None,
        "status": status,
        "days": days,
        "start_label": _date_label(start),
        "end_label": _date_label(end),
        "year": end.year,
        "total_days": (end - start).days + 1,
        "athletes": athletes,
        "leader": athletes[0] if athletes else None,
        "totals": {
            "distance": sum(a["distance"] for a in athletes),
            "activities": sum(a["activities"] for a in athletes),
            "athletes": len(athletes),
        },
    }


def current_challenge(snapshot, now):
    """The challenge to feature: running first, then upcoming, then finished."""
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("challenges"), list):
        return None
    views = [build_challenge(c, now) for c in snapshot["challenges"]]
    order = {"active": 0, "upcoming": 1, "finished": 2}
    return min(views, key=lambda view: order[view["status"]], default=None)
