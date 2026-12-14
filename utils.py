import json
import logging

import certifi
import requests
from azure.core import MatchConditions
from azure.core.exceptions import ResourceExistsError, ResourceModifiedError
from azure.storage.blob import BlobServiceClient

from leaderboard_view import CacheUnavailable
from config import (
    AZURE_STORAGE_CONNECTION_STRING,
    AZURE_STORAGE_CONTAINER,
    CACHE_BLOB_NAME,
    STRAVA_CLIENT_ID,
    STRAVA_CLIENT_SECRET,
    TOKEN_BLOB_NAME,
)


blob_service_client = BlobServiceClient.from_connection_string(
    AZURE_STORAGE_CONNECTION_STRING
)
token_blob_client = blob_service_client.get_blob_client(
    container=AZURE_STORAGE_CONTAINER, blob=TOKEN_BLOB_NAME
)
cache_blob_client = blob_service_client.get_blob_client(
    container=AZURE_STORAGE_CONTAINER, blob=CACHE_BLOB_NAME
)


def get_access_token(auth_code):
    """Exchange a Strava authorization code for athlete tokens."""
    response = requests.post(
        "https://www.strava.com/oauth/token",
        data={
            "client_id": STRAVA_CLIENT_ID,
            "client_secret": STRAVA_CLIENT_SECRET,
            "code": auth_code,
            "grant_type": "authorization_code",
        },
        timeout=(5, 20),
        verify=certifi.where(),
    )
    response.raise_for_status()
    return response.json()


def parse_token_records(blob_data):
    """Normalize the legacy root without treating corrupt credentials as empty."""
    records = json.loads(blob_data)
    if isinstance(records, dict):
        return [records]
    if not isinstance(records, list):
        raise ValueError("Token blob must contain an array or legacy object.")
    return records


def has_athlete_identity(token):
    """Match the Function's rule for records that identify an athlete."""
    if not isinstance(token, dict) or not isinstance(token.get("athlete"), dict):
        return False
    athlete_id = token["athlete"].get("id")
    return (type(athlete_id) is int or
            isinstance(athlete_id, str) and bool(athlete_id.strip()))


def merge_authorization(records, new_token):
    """Replace every record for the athlete with one record at the first position.

    Unrecognized records and other athletes, including their duplicates, are
    kept in place; the Function owns duplicate selection for other athletes.
    """
    athlete_id = str(new_token["athlete"]["id"])
    merged = []
    placed = False
    for record in records:
        if has_athlete_identity(record) and str(record["athlete"]["id"]) == athlete_id:
            if not placed:
                merged.append(new_token)
                placed = True
            continue
        merged.append(record)
    if not placed:
        merged.append(new_token)
    return merged


def save_tokens(new_token):
    """Merge a newly authorized athlete without losing concurrent updates."""
    if not has_athlete_identity(new_token):
        raise ValueError("Strava authorization payload has no usable athlete ID.")

    for _ in range(5):
        if token_blob_client.exists():
            downloader = token_blob_client.download_blob()
            records = parse_token_records(downloader.readall())
            records = merge_authorization(records, new_token)

            try:
                token_blob_client.upload_blob(
                    json.dumps(records),
                    overwrite=True,
                    etag=downloader.properties.etag,
                    match_condition=MatchConditions.IfNotModified,
                )
                return
            except ResourceModifiedError:
                continue
        else:
            try:
                token_blob_client.upload_blob(
                    json.dumps([new_token]), overwrite=False
                )
                return
            except ResourceExistsError:
                continue

    raise RuntimeError("Token data changed repeatedly; authorization was not saved.")


def load_cached_data():
    """Read leaderboard data produced by the separate Azure Function.

    A missing blob is the documented first-run state; any other storage or JSON
    failure raises CacheUnavailable so it is never shown as valid data.
    """
    try:
        if not cache_blob_client.exists():
            logging.warning("Leaderboard cache blob does not exist yet.")
            return {
                "last_updated": "N/A",
                "data": [],
                "monthly_leaders": {},
                "elevation_monthly_leaders": {},
            }
        blob_data = cache_blob_client.download_blob().readall()
    except Exception as exc:
        raise CacheUnavailable("storage unavailable") from exc
    try:
        return json.loads(blob_data)
    except ValueError as exc:
        raise CacheUnavailable("invalid JSON") from exc
