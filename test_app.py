import json
import os
import re
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from azure.core import MatchConditions
from azure.core.exceptions import ResourceExistsError, ResourceModifiedError

os.environ.setdefault("STRAVA_CLIENT_ID", "test")
os.environ.setdefault("STRAVA_CLIENT_SECRET", "test")
os.environ.setdefault("STRAVA_REDIRECT_URI", "https://example.test/exchange_token")
os.environ.setdefault("FLASK_SECRET_KEY", "test-secret-key")
os.environ.setdefault("SESSION_COOKIE_SECURE", "true")
os.environ.setdefault(
    "AZURE_STORAGE_CONNECTION_STRING",
    "DefaultEndpointsProtocol=https;AccountName=test;"
    "AccountKey=dGVzdA==;EndpointSuffix=core.windows.net",
)

import athlete_of_the_month
import leaderboard_view
import utils
from app import app


class OAuthTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def test_authorize_stores_and_sends_state(self):
        response = self.client.get(
            "/authorize", base_url="https://localhost"
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("state=", response.location)
        with self.client.session_transaction() as flask_session:
            self.assertTrue(flask_session["strava_oauth_state"])

    def test_callback_rejects_invalid_state(self):
        response = self.client.get(
            "/exchange_token?code=test&state=wrong",
            base_url="https://localhost",
        )
        self.assertEqual(response.status_code, 400)

    def test_session_cookie_is_hardened(self):
        self.assertTrue(app.config["SESSION_COOKIE_SECURE"])
        self.assertTrue(app.config["SESSION_COOKIE_HTTPONLY"])
        self.assertEqual(app.config["SESSION_COOKIE_SAMESITE"], "Lax")

    @patch("app.save_tokens")
    @patch("app.get_access_token")
    def test_callback_accepts_matching_state(self, get_access_token, save_tokens):
        get_access_token.return_value = {"athlete": {"id": 1}}
        with self.client.session_transaction() as flask_session:
            flask_session["strava_oauth_state"] = "expected"

        response = self.client.get(
            "/exchange_token?code=test&state=expected&scope=read,activity:read_all",
            base_url="https://localhost",
        )

        self.assertEqual(response.status_code, 302)
        get_access_token.assert_called_once_with("test")
        save_tokens.assert_called_once()


    @patch("app.save_tokens")
    @patch("app.get_access_token")
    def test_callback_without_activity_permission_saves_nothing(
        self, get_access_token, save_tokens
    ):
        for query in ("&scope=read", "&scope=", ""):
            with self.subTest(query=query):
                with self.client.session_transaction() as flask_session:
                    flask_session["strava_oauth_state"] = "expected"
                response = self.client.get(
                    f"/exchange_token?code=test&state=expected{query}",
                    base_url="https://localhost",
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("actividades", response.get_data(as_text=True))
        get_access_token.assert_not_called()
        save_tokens.assert_not_called()

    @patch("app.save_tokens")
    @patch("app.get_access_token")
    def test_callback_accepts_public_activity_permission(
        self, get_access_token, save_tokens
    ):
        get_access_token.return_value = {"athlete": {"id": 1}}
        with self.client.session_transaction() as flask_session:
            flask_session["strava_oauth_state"] = "expected"
        response = self.client.get(
            "/exchange_token?code=test&state=expected&scope=read,activity:read",
            base_url="https://localhost",
        )
        self.assertEqual(response.status_code, 302)
        save_tokens.assert_called_once()


class TokenStoreTestCase(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(
            patch.object(utils, "token_blob_client")
        )
        self.client.exists.return_value = True

    def downloader(self, records, etag="etag-1"):
        downloader = MagicMock()
        downloader.readall.return_value = json.dumps(records)
        downloader.properties.etag = etag
        return downloader

    def serve(self, records, etag="etag-1"):
        self.client.download_blob.return_value = self.downloader(records, etag)

    def written(self, call_index=-1):
        return json.loads(
            self.client.upload_blob.call_args_list[call_index].args[0]
        )


def token(athlete_id, refresh_token, **fields):
    return {
        "athlete": {"id": athlete_id},
        "access_token": f"test-access-{refresh_token}",
        "refresh_token": refresh_token,
        **fields,
    }


class RetainedTokenStoreTests(TokenStoreTestCase):
    def test_missing_blob_is_created_without_overwrite(self):
        self.client.exists.return_value = False
        new = token(1, "test-new")

        utils.save_tokens(new)

        self.assertEqual(self.written(), [new])
        self.assertIs(self.client.upload_blob.call_args.kwargs["overwrite"], False)

    def test_blob_created_concurrently_is_merged_on_retry(self):
        other = token(2, "test-other")
        self.client.exists.side_effect = [False, True]
        self.client.upload_blob.side_effect = [ResourceExistsError("exists"), None]
        self.serve([other])
        new = token(1, "test-new")

        utils.save_tokens(new)

        self.assertEqual(self.written(), [other, new])

    def test_legacy_object_root_is_written_as_array(self):
        self.serve(token(2, "test-other"))
        new = token(1, "test-new")

        utils.save_tokens(new)

        self.assertEqual(self.written(), [token(2, "test-other"), new])

    def test_write_is_conditional_on_etag(self):
        self.serve([], etag="etag-7")

        utils.save_tokens(token(1, "test-new"))

        kwargs = self.client.upload_blob.call_args.kwargs
        self.assertIs(kwargs["overwrite"], True)
        self.assertEqual(kwargs["etag"], "etag-7")
        self.assertEqual(kwargs["match_condition"], MatchConditions.IfNotModified)

    def test_concurrent_change_is_kept_after_retry(self):
        first = token(2, "test-other")
        concurrent = token(3, "test-concurrent")
        self.client.download_blob.side_effect = [
            self.downloader([first], "etag-1"),
            self.downloader([first, concurrent], "etag-2"),
        ]
        self.client.upload_blob.side_effect = [ResourceModifiedError("changed"), None]
        new = token(1, "test-new")

        utils.save_tokens(new)

        self.assertEqual(self.written(), [first, concurrent, new])
        self.assertEqual(self.client.upload_blob.call_args.kwargs["etag"], "etag-2")

    def test_repeated_conflicts_raise_after_five_attempts(self):
        self.serve([])
        self.client.upload_blob.side_effect = ResourceModifiedError("changed")

        with self.assertRaises(RuntimeError):
            utils.save_tokens(token(1, "test-new"))

        self.assertEqual(self.client.upload_blob.call_count, 5)


# The same unrecognized records the Function preserves (its TestTokenValidation).
UNRECOGNIZED_RECORDS = [
    None, 4, "invalid", [], {}, {"athlete": None}, {"athlete": []}, {"athlete": {}},
    *({"athlete": {"id": value}} for value in (None, [], {}, True, "", "  ")),
]


class UnrecognizedRecordTests(TokenStoreTestCase):
    def test_new_athlete_is_saved_beside_unrecognized_records(self):
        other = token(2, "test-other")
        stored = [other, *UNRECOGNIZED_RECORDS]
        self.serve(stored)
        new = token(1, "test-new")

        utils.save_tokens(new)

        self.assertEqual(self.written(), [*stored, new])

    def test_reauthorization_replaces_record_and_keeps_unrecognized_in_place(self):
        stored = [*UNRECOGNIZED_RECORDS[:5], token(1, "test-old"), *UNRECOGNIZED_RECORDS[5:]]
        self.serve(stored)
        new = token(1, "test-new")

        utils.save_tokens(new)

        self.assertEqual(
            self.written(),
            [*UNRECOGNIZED_RECORDS[:5], new, *UNRECOGNIZED_RECORDS[5:]],
        )


class SingleRecordPerAthleteTests(TokenStoreTestCase):
    def test_string_id_is_replaced_by_equal_integer_id(self):
        self.serve([token("123", "test-old"), token(2, "test-other")])
        new = token(123, "test-new")

        utils.save_tokens(new)

        self.assertEqual(self.written(), [new, token(2, "test-other")])

    def test_all_records_for_athlete_collapse_into_first_position(self):
        self.serve([
            token(1, "test-old-a"),
            token(2, "test-other"),
            token("1", "test-old-b"),
            token(3, "test-third"),
            token(1, "test-old-c"),
        ])
        new = token(1, "test-new")

        utils.save_tokens(new)

        self.assertEqual(
            self.written(),
            [new, token(2, "test-other"), token(3, "test-third")],
        )

    def test_other_athlete_duplicates_are_left_unchanged(self):
        duplicates = [
            token(2, "test-dup-a", expires_at=10),
            token("2", "test-dup-b", expires_at=20),
        ]
        self.serve(duplicates)
        new = token(1, "test-new")

        utils.save_tokens(new)

        self.assertEqual(self.written(), [*duplicates, new])

    def test_existing_athlete_keeps_position_and_new_athlete_is_appended(self):
        self.serve([token(2, "test-other"), token(1, "test-old"), token(3, "test-third")])

        utils.save_tokens(token(1, "test-new"))
        self.assertEqual(
            self.written(),
            [token(2, "test-other"), token(1, "test-new"), token(3, "test-third")],
        )

        self.serve([token(2, "test-other"), token(3, "test-third")])
        utils.save_tokens(token(4, "test-fourth"))
        self.assertEqual(
            self.written(),
            [token(2, "test-other"), token(3, "test-third"), token(4, "test-fourth")],
        )


class UnusableTokenStoreTests(TokenStoreTestCase):
    def test_unsupported_roots_fail_without_writes(self):
        for root in (None, 4, "invalid", True):
            with self.subTest(root=root):
                self.client.reset_mock()
                self.serve(root)
                with self.assertRaisesRegex(ValueError, "Token blob must contain"):
                    utils.save_tokens(token(1, "test-new"))
                self.client.upload_blob.assert_not_called()

    def test_invalid_json_fails_without_writes(self):
        downloader = self.downloader([])
        downloader.readall.return_value = b"{not json"
        self.client.download_blob.return_value = downloader

        with self.assertRaises(ValueError):
            utils.save_tokens(token(1, "test-new"))

        self.client.upload_blob.assert_not_called()

    def test_payload_without_usable_athlete_id_fails_before_storage_access(self):
        for payload in UNRECOGNIZED_RECORDS:
            with self.subTest(payload=payload):
                self.client.reset_mock()
                with self.assertRaisesRegex(ValueError, "no usable athlete ID"):
                    utils.save_tokens(payload)
                self.client.exists.assert_not_called()
                self.client.download_blob.assert_not_called()
                self.client.upload_blob.assert_not_called()


class CallbackStorageFailureTests(TokenStoreTestCase):
    def setUp(self):
        super().setUp()
        app.config.update(TESTING=True)
        self.http = app.test_client()
        self.exchange = self.enterContext(patch("app.get_access_token"))

    def call_back(self):
        with self.http.session_transaction() as flask_session:
            flask_session["strava_oauth_state"] = "expected"
        with self.assertLogs(app.logger, level="ERROR") as logs:
            response = self.http.get(
                "/exchange_token?code=test&state=expected&scope=read,activity:read_all",
                base_url="https://localhost",
            )
        return response, "\n".join(logs.output)

    def assert_generic_failure(self, response, log_text, secrets):
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.get_data(as_text=True),
            "Unable to complete Strava authorization.",
        )
        self.client.upload_blob.assert_not_called()
        for secret in secrets:
            self.assertNotIn(secret, log_text)

    def test_unusable_store_returns_generic_error_without_logging_secrets(self):
        stored = token(2, "test-stored-refresh")
        self.serve("invalid")
        self.exchange.return_value = token(1, "test-new-refresh")
        # Put stored credentials in the unusable root to prove they are not logged.
        self.client.download_blob.return_value.readall.return_value = json.dumps(
            json.dumps(stored)
        )

        response, log_text = self.call_back()

        self.assert_generic_failure(response, log_text, [
            "test-stored-refresh", "test-access-test-stored-refresh",
            "test-new-refresh", "test-access-test-new-refresh",
        ])

    def test_payload_without_athlete_id_returns_generic_error(self):
        self.exchange.return_value = {
            "access_token": "test-payload-access",
            "refresh_token": "test-payload-refresh",
        }

        response, log_text = self.call_back()

        self.assert_generic_failure(
            response, log_text, ["test-payload-access", "test-payload-refresh"]
        )
        self.client.download_blob.assert_not_called()


# Spec 002: modern leaderboard.
ROOT = os.path.dirname(os.path.abspath(__file__))
PANAMA = leaderboard_view.PANAMA_TZ
NOW = datetime(2026, 9, 29, 12, 0, tzinfo=PANAMA)


def snapshot_row(rank, name, activities, distance, elevation):
    return {"rank": rank, "name": name, "activities": activities,
            "distance": distance, "elevation": elevation}


SNAPSHOT = {
    "last_updated": "2026-09-29 11:15 AM",
    "data": [
        snapshot_row(1, "Ana Rodríguez", 142, 5234.6, 48210),
        snapshot_row(2, "Carlos Méndez", 128, 4987.2, 61340),
        snapshot_row(3, "Luis Batista", 119, 4512.8, 39875),
        snapshot_row(4, "María Castillo", 97, 3890.4, 52100),
        snapshot_row(5, "Jorge Pinzón", 105, 3654.1, 33420),
    ],
    "monthly_leaders": {
        "2026-08": {"athlete_id": "4", "name": "María Castillo", "distance": 612.4},
        "2026-07": {"athlete_id": "3", "name": "Luis Batista", "distance": 588.1},
        "2026-06": {"name": None, "distance": 0},
    },
}


class LeaderboardViewTests(unittest.TestCase):
    def test_totals_equal_sums_of_rows(self):
        view = leaderboard_view.build_leaderboard(SNAPSHOT, NOW)
        rows = SNAPSHOT["data"]
        self.assertEqual(view["totals"], {
            "distance": sum(r["distance"] for r in rows),
            "activities": sum(r["activities"] for r in rows),
            "elevation": sum(r["elevation"] for r in rows),
            "athletes": 5,
        })

    def test_athletes_keep_snapshot_order_and_ranks(self):
        rows = [snapshot_row(1, "B", 1, 10.0, 1), snapshot_row(2, "A", 1, 10.0, 1)]
        view = leaderboard_view.build_leaderboard({"data": rows}, NOW)
        self.assertEqual([(a["rank"], a["name"]) for a in view["athletes"]], [(1, "B"), (2, "A")])

    def test_missing_or_invalid_metrics_become_zero(self):
        view = leaderboard_view.build_leaderboard(
            {"data": [{"name": "Ana", "distance": 5.0}, {"name": "Bo", "distance": True}]}, NOW)
        first, second = view["athletes"]
        self.assertEqual((first["rank"], first["activities"], first["elevation"]), (1, 0, 0))
        self.assertEqual(second["distance"], 0)

    def test_bar_percentages_are_relative_to_each_metric_leader(self):
        view = leaderboard_view.build_leaderboard(SNAPSHOT, NOW)
        carlos = view["athletes"][1]
        self.assertEqual(view["athletes"][0]["pct_distance"], 100)
        self.assertEqual(carlos["pct_elevation"], 100)
        self.assertEqual(carlos["pct_distance"], round(4987.2 / 5234.6 * 100))

    def test_bar_percentage_has_a_visible_minimum(self):
        rows = [snapshot_row(1, "A", 1, 1000.0, 0), snapshot_row(2, "B", 1, 1.0, 0)]
        athletes = leaderboard_view.build_leaderboard({"data": rows}, NOW)["athletes"]
        self.assertEqual(athletes[1]["pct_distance"], leaderboard_view.MIN_BAR_PERCENT)
        self.assertEqual(athletes[0]["pct_elevation"], leaderboard_view.MIN_BAR_PERCENT)

    def test_initials(self):
        cases = {"Ana Rodríguez": "AR", "Élodie de la Peña": "ÉP", "Cher": "C",
                 "  ": "?", "3 Ríos": "3R", "Ana 2": "AN"}
        for name, expected in cases.items():
            with self.subTest(name=name):
                self.assertEqual(leaderboard_view.initials(name), expected)

    def test_avatar_tone_is_stable_and_in_range(self):
        tone = leaderboard_view.avatar_tone("Ana Rodríguez")
        self.assertEqual(tone, leaderboard_view.avatar_tone("Ana Rodríguez"))
        self.assertIn(tone, range(leaderboard_view.AVATAR_TONES))

    def test_storage_photos_are_not_used(self):
        # Spec 007: avatars use the Strava photo or initials only.
        self.assertFalse(hasattr(leaderboard_view, "athlete_image_url"))
        view = leaderboard_view.build_leaderboard(with_photos(SNAPSHOT), NOW)
        for entry in view["athletes"] + view["recent_winners"]:
            self.assertNotIn("photo_url", entry)

    def test_number_format_rounds_half_up_like_the_browser(self):
        # Intl.NumberFormat (halfExpand) shows these as below; the server must match.
        cases = [((5234.65, 1), "5,234.7"), ((0.05, 1), "0.1"), ((48210.5, 0), "48,211"),
                 ((1.25, 1), "1.3"), ((2.675, 2), "2.68"), ((99.6, 0), "100")]
        for (value, decimals), expected in cases:
            with self.subTest(value=value):
                self.assertEqual(leaderboard_view.format_number(value, decimals), expected)

    def test_athletes_carry_athlete_id(self):
        rows = [dict(snapshot_row(1, "A", 1, 1.0, 1), athlete_id="42"), snapshot_row(2, "B", 1, 1.0, 1)]
        athletes = leaderboard_view.build_leaderboard({"data": rows}, NOW)["athletes"]
        self.assertEqual([a["athlete_id"] for a in athletes], ["42", None])

    def test_number_format_uses_panama_convention(self):
        self.assertEqual(leaderboard_view.format_number(5234.6, 1), "5,234.6")
        self.assertEqual(leaderboard_view.format_number(48210), "48,210")
        self.assertEqual(leaderboard_view.format_number(None, 1), "0.0")

    def test_empty_and_invalid_snapshots(self):
        for snapshot in ({}, {"data": []}, None, "invalid"):
            with self.subTest(snapshot=snapshot):
                view = leaderboard_view.build_leaderboard(snapshot, NOW)
                self.assertEqual(view["athletes"], [])
                self.assertEqual(view["totals"]["athletes"], 0)
                self.assertEqual(view["freshness"]["display"], "N/A")


class FreshnessTests(unittest.TestCase):
    def at_age(self, age):
        updated = NOW - age
        return leaderboard_view.freshness(updated.strftime("%Y-%m-%d %I:%M %p"), NOW)

    def test_stale_only_after_three_hours(self):
        cases = {timedelta(hours=2, minutes=59): False, timedelta(hours=3): False,
                 timedelta(hours=3, minutes=1): True}
        for age, stale in cases.items():
            with self.subTest(age=age):
                self.assertIs(self.at_age(age)["stale"], stale)

    def test_relative_age_text(self):
        cases = {timedelta(0): "hace un momento", timedelta(minutes=25): "hace 25 min",
                 timedelta(hours=3, minutes=5): "hace 3 h", timedelta(days=1): "hace 1 día",
                 timedelta(days=3, hours=2): "hace 3 días"}
        for age, text in cases.items():
            with self.subTest(age=age):
                self.assertEqual(self.at_age(age)["relative"], text)

    def test_future_timestamp_is_not_negative(self):
        self.assertEqual(self.at_age(-timedelta(minutes=10))["relative"], "hace un momento")

    def test_label_uses_spanish_panama_time(self):
        result = leaderboard_view.freshness("2026-09-29 09:05 PM", NOW + timedelta(hours=10))
        self.assertEqual(result["label"], "29 sep, 9:05 p. m.")
        self.assertEqual(result["display"], "2026-09-29 09:05 PM")

    def test_utc_now_is_compared_in_panama_time(self):
        now_utc = datetime(2026, 9, 29, 17, 0, tzinfo=timezone.utc)  # 12:00 in Panama
        self.assertEqual(
            leaderboard_view.freshness("2026-09-29 11:30 AM", now_utc)["relative"], "hace 30 min")

    def test_unparseable_times_show_no_relative_age(self):
        for value in ("N/A", "yesterday", "", None, 12):
            with self.subTest(value=value):
                result = leaderboard_view.freshness(value, NOW)
                self.assertIsNone(result["relative"])
                self.assertIs(result["stale"], False)


class RecentWinnersTests(unittest.TestCase):
    def test_latest_completed_months_newest_first(self):
        winners = leaderboard_view.recent_winners(SNAPSHOT["monthly_leaders"], NOW)
        self.assertEqual([m["month_name"] for m in winners], ["Agosto", "Julio", "Junio", "Mayo"])
        self.assertEqual(winners[0]["name"], "María Castillo")
        self.assertEqual(winners[0]["initials"], "MC")
        self.assertEqual([m["has_winner"] for m in winners], [True, True, False, False])

    def test_january_has_no_completed_months(self):
        january = datetime(2026, 1, 15, tzinfo=PANAMA)
        self.assertEqual(leaderboard_view.recent_winners(SNAPSHOT["monthly_leaders"], january), [])

    def test_february_has_only_january(self):
        february = datetime(2026, 2, 3, tzinfo=PANAMA)
        leaders = {"2026-01": {"name": "Ana Rodríguez", "distance": 300.0}}
        winners = leaderboard_view.recent_winners(leaders, february)
        self.assertEqual([(m["month_name"], m["name"]) for m in winners], [("Enero", "Ana Rodríguez")])


class LeaderboardPageTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()
        self.clock = self.enterContext(patch("app.datetime"))
        self.clock.now.return_value = NOW.astimezone(timezone.utc)
        self.enterContext(patch("utils.token_blob_client"))
        self.cache_client = self.enterContext(patch("utils.cache_blob_client"))
        self.strava = self.enterContext(patch("utils.requests.post"))

    def page(self, snapshot, path="/"):
        target = ("athlete_of_the_month.load_cached_data" if path == "/athlete_of_the_month"
                  else "app.load_cached_data")
        with patch(target, return_value=snapshot):
            response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.strava.assert_not_called()
        self.cache_client.upload_blob.assert_not_called()
        return response.get_data(as_text=True)

    def test_podium_and_rows_are_rendered_on_the_server(self):
        html = self.page(SNAPSHOT)
        podium = html.split("data-podium>")[1].split("</ol>")[0]
        rows = html.split("data-rows>")[1].split("</ol>")[0]
        self.assertEqual(podium.count("podium__item--"), 3)
        self.assertIn("Ana Rodríguez", podium)
        self.assertIn("1.er lugar", podium)
        self.assertEqual(rows.count('class="row"'), 2)
        self.assertIn("María Castillo", rows)
        self.assertIn("5,234.6", podium)
        self.assertIn("97 rodadas · 52,100 m", rows)

    def test_totals_and_copy(self):
        html = self.page(SNAPSHOT)
        for text in ("Ranking de la comunidad", "Temporada 2026", "22,279", "591",
                     "234.9", "Kilómetros", "Buscar atleta", "Distancia", "Altimetría"):
            self.assertIn(text, html)

    def test_small_rankings_render_available_places_only(self):
        for count in (1, 2, 3):
            with self.subTest(count=count):
                html = self.page({"last_updated": "N/A", "data": SNAPSHOT["data"][:count]})
                podium = html.split("data-podium>")[1].split("</ol>")[0]
                self.assertEqual(podium.count("podium__item--"), count)
                self.assertRegex(html, r"data-ranking-section\s+hidden")

    def test_empty_snapshot_shows_empty_state(self):
        html = self.page({"last_updated": "N/A", "data": [], "monthly_leaders": {}})
        self.assertIn("Aún no hay datos del ranking", html)
        self.assertIn("Última actualización: N/A", html)
        self.assertNotIn("data-podium", html)

    def test_fresh_and_stale_states(self):
        fresh = self.page(SNAPSHOT)
        self.assertIn("Actualizado hace 45 min · 29 sep, 11:15 a. m.", fresh)
        self.assertNotIn("Datos con retraso", fresh)
        stale = self.page(dict(SNAPSHOT, last_updated="2026-09-29 08:30 AM"))
        self.assertIn("Datos con retraso", stale)
        self.assertIn("hace 3 h", stale)

    def test_data_island_escapes_markup_in_names(self):
        hostile = dict(SNAPSHOT, data=[snapshot_row(1, "</script><script>alert(1)</script>", 1, 1.0, 1)])
        html = self.page(hostile)
        island = html.split("data-ranking>")[1].split("</script>")[0]
        self.assertNotIn("<", island)
        self.assertEqual(json.loads(island)[0]["name"], "</script><script>alert(1)</script>")
        self.assertNotIn("<script>alert(1)", html)

    def test_controls_are_labelled_and_need_javascript(self):
        html = self.page(SNAPSHOT)
        self.assertIn('<label class="search__label" for="buscar">', html)
        self.assertIn('aria-pressed="true" data-metric-button="distance"', html)
        self.assertIn('aria-pressed="false" data-metric-button="elevation"', html)
        self.assertRegex(html, r'class="controls" data-requires-js hidden')
        self.assertIn('aria-live="polite"', html)

    def test_connect_button_consent_and_attribution(self):
        html = self.page(SNAPSHOT)
        join = html.split('id="unete"')[1].split("</section>")[0]
        self.assertIn('href="/authorize"', join)
        self.assertIn("img/strava-connect-orange.svg", join)
        self.assertIn('alt="Connect with Strava"', join)
        self.assertIn("tu nombre, tu foto de perfil y tus totales aparecerán públicamente", join)
        self.assertIn("img/strava-powered-black.svg", html)
        self.assertEqual(html.count('id="unete"'), 1)

    def test_sidebar_shows_recent_winners(self):
        html = self.page(SNAPSHOT)
        sidebar = html.split('class="sidebar"')[1].split("</aside>")[0]
        self.assertIn("Agosto 2026", sidebar)
        self.assertIn("María Castillo", sidebar)
        self.assertIn("612.4", sidebar)
        self.assertIn("Luis Batista", sidebar)
        self.assertIn("Junio", sidebar)
        self.assertIn("Aún no hay ganador", sidebar)

    def test_share_links_fall_back_to_whatsapp(self):
        html = self.page(SNAPSHOT)
        self.assertEqual(html.count("data-share>"), 2)
        self.assertIn("https://wa.me/?text=%C2%A1Chequea%20el%20Ranking%20de%20Bicipasieros", html)

    def test_both_pages_share_navigation_and_theme(self):
        month = datetime(2026, 9, 29, 12, 0, tzinfo=PANAMA)
        with patch("athlete_of_the_month.datetime") as clock:
            clock.now.return_value = month
            monthly = self.page(SNAPSHOT, "/athlete_of_the_month")
        home = self.page(SNAPSHOT)
        for html in (home, monthly):
            self.assertIn("css/app.css", html)
            self.assertIn("js/app.js", html)
            self.assertIn("data-theme-toggle", html)
            self.assertIn('class="tabbar"', html)
            self.assertIn('class="topnav"', html)
        self.assertRegex(home, r'class="topnav__link" href="/"\s+aria-current="page"')
        self.assertRegex(monthly, r'href="/athlete_of_the_month"\s+aria-current="page"')

    def test_monthly_page_shows_months_newest_first(self):
        with patch("athlete_of_the_month.datetime") as clock:
            clock.now.return_value = datetime(2026, 9, 29, 12, 0, tzinfo=PANAMA)
            html = self.page(SNAPSHOT, "/athlete_of_the_month")
        positions = [html.index(month) for month in ("Septiembre", "Agosto", "Julio", "Junio", "Enero")]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("Próximos meses: octubre, noviembre y diciembre.", html)
        self.assertNotIn("blob.core.windows.net/images", html)
        self.assertIn("Última actualización: 2026-09-29 11:15 AM", html)

    def test_manifest_still_served(self):
        manifest = self.client.get("/manifest.json").get_json()
        self.assertEqual(manifest["name"], "Ranking Bicipasieros")
        self.assertEqual(manifest["display"], "standalone")

    def test_logo_is_served_by_the_app(self):
        # Spec 007: header, home-screen icon and manifest use the app's own logo.
        html = self.page(SNAPSHOT)
        self.assertIn('<link rel="apple-touch-icon" href="/static/img/logo.jpg">', html)
        self.assertIn('class="brand__logo" src="/static/img/logo.jpg"', html)
        icon = self.client.get("/manifest.json").get_json()["icons"][0]
        self.assertEqual(icon, {"src": "/static/img/logo.jpg", "sizes": "279x227", "type": "image/jpeg"})
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "static", "img", "logo.jpg")))



# Spec 003: Strava profile photos.
STRAVA_PHOTO = "https://dgalywyr863hv.cloudfront.net/pictures/athletes/4/large.jpg"


def with_photos(snapshot):
    snapshot = json.loads(json.dumps(snapshot))
    snapshot["data"][3]["photo_url"] = STRAVA_PHOTO
    snapshot["data"][4]["photo_url"] = None
    snapshot["monthly_leaders"]["2026-08"]["photo_url"] = STRAVA_PHOTO
    return snapshot


class StravaPhotoViewTests(unittest.TestCase):
    def test_only_https_urls_are_accepted(self):
        cases = [(STRAVA_PHOTO, STRAVA_PHOTO), ("http://example.test/a.jpg", None),
                 ("avatar/athlete/large.png", None), ("", None), (None, None), (7, None)]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(leaderboard_view.strava_photo_url(value), expected)

    def test_athletes_and_winners_carry_strava_photos(self):
        view = leaderboard_view.build_leaderboard(with_photos(SNAPSHOT), NOW)
        self.assertEqual(view["athletes"][3]["strava_photo_url"], STRAVA_PHOTO)
        self.assertIsNone(view["athletes"][4]["strava_photo_url"])
        self.assertEqual(view["recent_winners"][0]["strava_photo_url"], STRAVA_PHOTO)
        self.assertIsNone(view["recent_winners"][1]["strava_photo_url"])

    def test_snapshots_without_photo_fields_still_work(self):
        view = leaderboard_view.build_leaderboard(SNAPSHOT, NOW)
        self.assertTrue(all(a["strava_photo_url"] is None for a in view["athletes"]))
        self.assertTrue(all("photo_url" not in a for a in view["athletes"]))


class StravaPhotoPageTests(LeaderboardPageTests):
    """Reuses the page fixture; the inherited tests also run against photo snapshots."""

    def page(self, snapshot, path="/"):
        return super().page(with_photos(snapshot) if snapshot.get("data") and len(snapshot["data"]) > 4 else snapshot, path)

    def avatar_img(self, html, name):
        row = html.split(f'data-field="name">{name}<')[0].rsplit('<li class="row">', 1)[1]
        return re.search(r"<img [^>]*>", row).group(0)

    def avatar(self, html, name):
        row = html.split(f'data-field="name">{name}<')[0].rsplit('<li class="row">', 1)[1]
        return row.split('data-field="avatar"', 1)[1].split("</span>\n</span>")[0]

    def test_strava_photo_without_storage_fallback(self):
        img = self.avatar_img(self.page(SNAPSHOT), "María Castillo")
        self.assertIn(f'src="{STRAVA_PHOTO}"', img)
        self.assertNotIn("data-fallback", img)
        self.assertIn('onerror="this.remove()"', img)
        self.assertIn('referrerpolicy="no-referrer"', img)

    def test_initials_only_without_strava_photo(self):
        avatar = self.avatar(self.page(SNAPSHOT), "Jorge Pinzón")
        self.assertIn(">JP<", avatar)
        self.assertNotIn("<img", avatar)

    def test_no_page_uses_storage_images(self):
        with patch("athlete_of_the_month.datetime") as clock:
            clock.now.return_value = datetime(2026, 9, 29, 12, 0, tzinfo=PANAMA)
            monthly = self.page(SNAPSHOT, "/athlete_of_the_month")
        for html in (self.page(SNAPSHOT), monthly):
            self.assertNotIn("blob.core.windows.net", html)

    def test_data_island_carries_strava_photo(self):
        html = self.page(SNAPSHOT)
        island = json.loads(html.split("data-ranking>")[1].split("</script>")[0])
        self.assertEqual(island[3]["strava_photo_url"], STRAVA_PHOTO)
        self.assertIsNone(island[4]["strava_photo_url"])

    def test_sidebar_and_monthly_page_use_strava_photo(self):
        home = self.page(SNAPSHOT)
        sidebar = home.split('class="sidebar"')[1].split("</aside>")[0]
        self.assertIn(f'src="{STRAVA_PHOTO}"', sidebar)
        with patch("athlete_of_the_month.datetime") as clock:
            clock.now.return_value = datetime(2026, 9, 29, 12, 0, tzinfo=PANAMA)
            monthly = self.page(SNAPSHOT, "/athlete_of_the_month")
        august = monthly.split('class="monthly-featured"')[1].split("</section>")[0]
        self.assertIn("avatar--featured", august)
        self.assertIn(f'src="{STRAVA_PHOTO}"', august)
        self.assertIn(">MC<", august)
        july = monthly.split(">Julio<")[1].split("</li>")[0]
        self.assertIn(">LB<", july)
        self.assertNotIn("<img", july)
        self.assertNotIn("logo.jpg", august + july)



# Spec 004: monthly winners redesign.
def monthly_snapshot():
    return {
        "last_updated": "2026-09-29 11:15 AM",
        "monthly_leaders": {
            "2026-08": {"athlete_id": "4", "name": "María Castillo", "distance": 612.4, "photo_url": STRAVA_PHOTO},
            "2026-07": {"athlete_id": "3", "name": "Luis Batista", "distance": 588.1},
            "2026-06": {"name": None, "distance": 0},
            "2026-05": {"athlete_id": "1", "name": "Ana Rodríguez", "distance": 655.25},
        },
        "elevation_monthly_leaders": {
            "2026-08": {"athlete_id": "2", "name": "Carlos Méndez", "elevation": 8420.4},
            "2026-07": {"athlete_id": "4", "name": "María Castillo", "elevation": 7910.0, "photo_url": STRAVA_PHOTO},
            "2026-06": {"name": None, "elevation": 0},
        },
    }


SEPTEMBER = datetime(2026, 9, 15, 12, tzinfo=PANAMA)


class MonthlyViewTests(unittest.TestCase):
    def build(self, snapshot=None, now=SEPTEMBER):
        return leaderboard_view.build_monthly(snapshot if snapshot is not None else monthly_snapshot(), now)

    def test_september_order_and_states(self):
        view = self.build()
        self.assertEqual(view["year"], 2026)
        self.assertEqual(view["in_progress"], "Septiembre")
        self.assertEqual([m["month_name"] for m in view["completed"]],
                         ["Agosto", "Julio", "Junio", "Mayo", "Abril", "Marzo", "Febrero", "Enero"])
        self.assertEqual(view["featured"]["month_name"], "Agosto")
        self.assertEqual([m["month_name"] for m in view["earlier"]][0], "Julio")
        self.assertEqual(view["upcoming"], "octubre, noviembre y diciembre")
        self.assertEqual(view["last_updated"], "2026-09-29 11:15 AM")

    def test_twelve_months_are_always_accounted_for(self):
        for month in range(1, 13):
            with self.subTest(month=month):
                view = self.build(now=datetime(2026, month, 10, tzinfo=PANAMA))
                self.assertEqual(len(view["completed"]) + 1 + view["upcoming_count"], 12)

    def test_january_has_no_completed_months(self):
        view = self.build(now=datetime(2026, 1, 3, tzinfo=PANAMA))
        self.assertEqual(view["in_progress"], "Enero")
        self.assertEqual(view["completed"], [])
        self.assertIsNone(view["featured"])
        self.assertEqual(view["earlier"], [])
        self.assertTrue(view["upcoming"].startswith("febrero, marzo"))
        self.assertTrue(view["upcoming"].endswith("noviembre y diciembre"))

    def test_upcoming_text_for_last_months(self):
        cases = {11: "diciembre", 12: "", 10: "noviembre y diciembre"}
        for month, text in cases.items():
            with self.subTest(month=month):
                self.assertEqual(self.build(now=datetime(2026, month, 2, tzinfo=PANAMA))["upcoming"], text)

    def test_months_follow_panama_time(self):
        utc_now = datetime(2026, 10, 1, 3, 0, tzinfo=timezone.utc)  # Sept 30, 10 p.m. in Panama
        self.assertEqual(self.build(now=utc_now)["in_progress"], "Septiembre")

    def test_winner_entries(self):
        august = self.build()["featured"]
        distance, elevation = august["distance"], august["elevation"]
        self.assertEqual(distance["state"], "winner")
        self.assertEqual((distance["name"], distance["value"], distance["unit"]), ("María Castillo", "612.4", "km"))
        self.assertEqual(distance["initials"], "MC")
        self.assertEqual(distance["strava_photo_url"], STRAVA_PHOTO)
        self.assertNotIn("photo_url", distance)
        self.assertIn(distance["tone"], range(leaderboard_view.AVATAR_TONES))
        self.assertEqual((elevation["name"], elevation["value"], elevation["unit"]), ("Carlos Méndez", "8,420", "m"))
        self.assertIsNone(elevation["strava_photo_url"])

    def test_same_athlete_can_win_each_category(self):
        view = self.build()
        winners = {(m["month_name"], c, m[c].get("name")) for m in view["completed"] for c in ("distance", "elevation")}
        self.assertIn(("Agosto", "distance", "María Castillo"), winners)
        self.assertIn(("Julio", "elevation", "María Castillo"), winners)

    def test_value_formatting(self):
        may = [m for m in self.build()["completed"] if m["month_name"] == "Mayo"][0]
        self.assertEqual(may["distance"]["value"], "655.3")  # half-up since spec 005

    def test_no_winner_and_no_activity_states(self):
        completed = {m["month_name"]: m for m in self.build()["completed"]}
        self.assertEqual(completed["Junio"]["distance"]["state"], "no_winner")
        self.assertEqual(completed["Junio"]["elevation"]["state"], "no_winner")
        self.assertEqual(completed["Mayo"]["elevation"]["state"], "no_activity")
        self.assertEqual(completed["Abril"]["distance"]["state"], "no_activity")

    def test_missing_elevation_map_is_unavailable(self):
        snapshot = monthly_snapshot()
        del snapshot["elevation_monthly_leaders"]
        view = self.build(snapshot)
        self.assertTrue(all(m["elevation"]["state"] == "unavailable" for m in view["completed"]))
        self.assertEqual(view["featured"]["distance"]["state"], "winner")

    def test_previous_year_snapshot_after_new_year(self):
        snapshot = {"monthly_leaders": {"2025-12": {"name": "Ana Rodríguez", "distance": 500.0}},
                    "elevation_monthly_leaders": {}}
        view = self.build(snapshot, now=datetime(2026, 2, 2, tzinfo=PANAMA))
        self.assertEqual([m["month_name"] for m in view["completed"]], ["Enero"])
        self.assertEqual(view["featured"]["distance"]["state"], "no_activity")

    def test_empty_and_invalid_snapshots(self):
        for snapshot in ({}, None, "invalid", {"monthly_leaders": "bad", "elevation_monthly_leaders": []}):
            with self.subTest(snapshot=snapshot):
                view = leaderboard_view.build_monthly(snapshot, SEPTEMBER)
                self.assertEqual(len(view["completed"]), 8)
                self.assertEqual(view["last_updated"], "N/A")
                self.assertTrue(all(m["distance"]["state"] in ("no_activity", "unavailable") for m in view["completed"]))



class MonthlyPageTests(LeaderboardPageTests):
    """Page tests for spec 004; inherits the shared page fixture."""

    def monthly(self, snapshot=None, now=SEPTEMBER):
        with patch("athlete_of_the_month.datetime") as clock:
            clock.now.return_value = now
            return self.page(snapshot if snapshot is not None else monthly_snapshot(), "/athlete_of_the_month")

    def section(self, html, css_class):
        return html.split(f'class="{css_class}', 1)[1].split("</section>")[0]

    def test_structure_in_order(self):
        html = self.monthly()
        order = [html.index(marker) for marker in
                 ('class="monthly-progress', 'class="monthly-featured', 'class="monthly-earlier', 'class="monthly-upcoming')]
        self.assertEqual(order, sorted(order))
        progress = self.section(html, "monthly-progress")
        self.assertIn("Septiembre", progress)
        self.assertIn("En curso", progress)
        self.assertIn("El ganador se anuncia cuando termine el mes.", progress)
        self.assertIn("Agosto", self.section(html, "monthly-featured"))
        earlier = self.section(html, "monthly-earlier")
        months = [earlier.index(m) for m in ("Julio", "Junio", "Mayo", "Abril", "Marzo", "Febrero", "Enero")]
        self.assertEqual(months, sorted(months))
        self.assertIn("Próximos meses: octubre, noviembre y diciembre.", html)

    def test_both_categories_render_for_every_completed_month(self):
        html = self.monthly()
        self.assertEqual(html.count('data-category="distance"'), 8)
        self.assertEqual(html.count('data-category="elevation"'), 8)
        featured = self.section(html, "monthly-featured")
        self.assertIn("María Castillo", featured)
        self.assertIn("612.4", featured)
        self.assertIn("Carlos Méndez", featured)
        self.assertIn("8,420", featured)

    def test_category_switch_needs_javascript_and_is_labelled(self):
        html = self.monthly()
        self.assertRegex(html, r'class="controls" data-requires-js hidden')
        self.assertIn('aria-label="Categoría"', html)
        self.assertIn('aria-pressed="true" data-category-button="distance">Distancia<', html)
        self.assertIn('aria-pressed="false" data-category-button="elevation">Altimetría<', html)
        self.assertIn("data-category-status", html)
        self.assertIn("data-monthly", html)

    def test_state_copy(self):
        html = self.monthly()
        june = html.split(">Junio<")[1].split("</li>")[0]
        self.assertEqual(june.count("Sin ganador: todos los atletas activos ya ganaron esta categoría este año."), 2)
        may = html.split(">Mayo<")[1].split("</li>")[0]
        self.assertIn("Ana Rodríguez", may)
        self.assertIn("Sin actividad este mes.", may)
        snapshot = monthly_snapshot()
        del snapshot["elevation_monthly_leaders"]
        self.assertIn("Categoría no disponible.", self.monthly(snapshot))

    def test_january_shows_only_progress_and_upcoming(self):
        html = self.monthly(now=datetime(2026, 1, 5, tzinfo=PANAMA))
        self.assertIn("Enero", self.section(html, "monthly-progress"))
        self.assertNotIn('class="monthly-featured', html)
        self.assertNotIn('class="monthly-earlier', html)
        self.assertNotIn("data-category-button", html)
        self.assertIn("Próximos meses: febrero, marzo", html)

    def test_december_has_no_upcoming_line(self):
        html = self.monthly(now=datetime(2026, 12, 5, tzinfo=PANAMA))
        self.assertNotIn('class="monthly-upcoming', html)
        self.assertEqual(html.count('data-category="distance"'), 11)

    def test_empty_cache_is_usable(self):
        html = self.monthly({})
        self.assertIn("Última actualización: N/A", html)
        self.assertIn("Categoría no disponible.", html)



# Spec 005: tie-breaking (web side).
class SharedRankPageTests(LeaderboardPageTests):
    """Published ranks may repeat; the podium and list must show them correctly."""

    def ranked_snapshot(self, ranks):
        rows = [dict(row, rank=rank) for row, rank in zip(SNAPSHOT["data"], ranks)]
        return dict(SNAPSHOT, data=rows)

    def podium_items(self, html):
        podium = html.split("data-podium>", 1)[1].split("</ol>")[0]
        return re.findall(r'<li class="(podium__item[^"]*)"[^>]*>.*?data-field="place">([^<]*)<', podium, re.S)

    def first_row_rank(self, html):
        rows = html.split("data-rows>", 1)[1]
        return re.search(r'data-field="rank">(\d+)<', rows).group(1)

    def test_shared_first_place(self):
        items = self.podium_items(self.page(self.ranked_snapshot([1, 1, 3, 4, 5])))
        self.assertEqual(items, [
            ("podium__item podium__slot--1 podium__item--rank-1", "1.er lugar"),
            ("podium__item podium__slot--2 podium__item--rank-1", "1.er lugar"),
            ("podium__item podium__slot--3 podium__item--rank-3", "3.er lugar"),
        ])

    def test_shared_second_place(self):
        html = self.page(self.ranked_snapshot([1, 2, 2, 4, 5]))
        self.assertEqual([place for _, place in self.podium_items(html)],
                         ["1.er lugar", "2.º lugar", "2.º lugar"])
        self.assertEqual(self.first_row_rank(html), "4")

    def test_tie_beyond_the_podium_heads_the_list(self):
        html = self.page(self.ranked_snapshot([1, 2, 3, 3, 5]))
        self.assertEqual([place for _, place in self.podium_items(html)],
                         ["1.er lugar", "2.º lugar", "3.er lugar"])
        self.assertEqual(self.first_row_rank(html), "3")

    def test_four_way_tie_and_sequential_classes(self):
        html = self.page(self.ranked_snapshot([1, 1, 1, 1, 5]))
        self.assertEqual(len(self.podium_items(html)), 3)
        self.assertEqual(self.first_row_rank(html), "1")
        four = self.ranked_snapshot([1, 2, 3, 4, 5])
        self.assertEqual([c for c, _ in self.podium_items(self.page(four))],
                         ["podium__item podium__slot--1 podium__item--rank-1",
                          "podium__item podium__slot--2 podium__item--rank-2",
                          "podium__item podium__slot--3 podium__item--rank-3"])

    def test_template_uses_slot_and_rank_classes(self):
        html = self.page(SNAPSHOT)
        template = html.split("data-podium-template>", 1)[1].split("</template>")[0]
        self.assertIn("podium__slot--1", template)
        self.assertIn("podium__item--rank-1", template)



# Spec 006: visible cache failures.
class LoadCachedDataTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(patch.object(utils, "cache_blob_client"))
        self.client.exists.return_value = True

    def serve(self, body):
        self.client.download_blob.return_value.readall.return_value = body

    def test_missing_blob_keeps_the_empty_structure(self):
        self.client.exists.return_value = False
        with self.assertLogs(level="WARNING"):
            self.assertEqual(utils.load_cached_data()["data"], [])

    def test_valid_json_is_returned(self):
        self.serve(b'{"data": [], "last_updated": "N/A"}')
        self.assertEqual(utils.load_cached_data(), {"data": [], "last_updated": "N/A"})

    def test_storage_errors_become_cache_unavailable(self):
        for failing in ("exists", "download_blob"):
            with self.subTest(failing=failing):
                self.client.reset_mock()
                self.client.exists.return_value = True
                getattr(self.client, failing).side_effect = RuntimeError("secret-connection-detail")
                with self.assertRaises(leaderboard_view.CacheUnavailable) as caught:
                    utils.load_cached_data()
                self.assertEqual(caught.exception.kind, "storage unavailable")
                self.assertNotIn("secret-connection-detail", str(caught.exception))
                getattr(self.client, failing).side_effect = None

    def test_invalid_json_becomes_cache_unavailable(self):
        self.serve(b'{"data": [ broken')
        with self.assertRaises(leaderboard_view.CacheUnavailable) as caught:
            utils.load_cached_data()
        self.assertEqual(caught.exception.kind, "invalid JSON")


class CacheStructureTests(unittest.TestCase):
    def ranking_kind(self, snapshot):
        with self.assertRaises(leaderboard_view.CacheUnavailable) as caught:
            leaderboard_view.check_ranking(snapshot)
        return caught.exception.kind

    def test_valid_rankings_pass(self):
        for snapshot in (SNAPSHOT, with_photos(SNAPSHOT), {"data": []}, {"last_updated": "N/A"},
                         {"data": [{"name": "Ana", "activities": 0, "distance": 0, "elevation": 0.5}]}):
            with self.subTest(snapshot=str(snapshot)[:40]):
                self.assertIsNone(leaderboard_view.check_ranking(snapshot))

    def test_invalid_roots(self):
        for root in ([1, 2], "text", 7, None, True):
            with self.subTest(root=root):
                self.assertEqual(self.ranking_kind(root), "invalid structure: root")

    def test_invalid_rows(self):
        row = snapshot_row(1, "Ana", 3, 10.0, 100)
        cases = [
            ({"data": {"a": 1}}, "data"),
            ({"data": ["x"]}, "data[0]"),
            ({"data": [row, dict(row, name="")]}, "data[1].name"),
            ({"data": [dict(row, name=None)]}, "data[0].name"),
            ({"data": [{k: v for k, v in row.items() if k != "name"}]}, "data[0].name"),
            ({"data": [dict(row, distance="5")]}, "data[0].distance"),
            ({"data": [dict(row, elevation=None)]}, "data[0].elevation"),
            ({"data": [dict(row, activities=True)]}, "data[0].activities"),
            ({"data": [dict(row, rank=1.5)]}, "data[0].rank"),
        ]
        for snapshot, field in cases:
            with self.subTest(field=field):
                self.assertEqual(self.ranking_kind(snapshot), f"invalid structure: {field}")

    def test_monthly_maps(self):
        self.assertIsNone(leaderboard_view.check_monthly(SNAPSHOT))
        self.assertIsNone(leaderboard_view.check_monthly(monthly_snapshot()))
        self.assertIsNone(leaderboard_view.check_monthly({"data": []}))  # maps may be absent
        cases = [
            ({"monthly_leaders": [1]}, "monthly_leaders"),
            ({"elevation_monthly_leaders": "x"}, "elevation_monthly_leaders"),
            ({"monthly_leaders": {"2026-01": 5}}, "monthly_leaders[2026-01]"),
            ({"monthly_leaders": {"2026-01": {"name": 7}}}, "monthly_leaders[2026-01].name"),
        ]
        for snapshot, field in cases:
            with self.subTest(field=field):
                self.assertEqual(leaderboard_view.check_monthly(snapshot), f"invalid structure: {field}")


UNAVAILABLE_TEXT = "El ranking no está disponible en este momento. Vuelve a intentarlo en unos minutos."
BAD_ROW = dict(SNAPSHOT, data=[SNAPSHOT["data"][0], {"distance": 5}])
FAILURES = {
    "storage unavailable": leaderboard_view.CacheUnavailable("storage unavailable"),
    "invalid JSON": leaderboard_view.CacheUnavailable("invalid JSON"),
    "invalid structure: root": [1, 2],
    "invalid structure: data": dict(SNAPSHOT, data={"a": 1}),
    "invalid structure: data[0]": dict(SNAPSHOT, data=["x"]),
    "invalid structure: data[1].name": BAD_ROW,
}


class UnavailablePageTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()
        self.strava = self.enterContext(patch("utils.requests.post"))
        self.cache_client = self.enterContext(patch("utils.cache_blob_client"))

    def get(self, path, failure):
        target = "app.load_cached_data" if path == "/" else "athlete_of_the_month.load_cached_data"
        loader = {"side_effect": failure} if isinstance(failure, Exception) else {"return_value": failure}
        with patch(target, **loader), self.assertLogs(app.logger, level="ERROR") as logs:
            response = self.client.get(path)
        return response, logs.output

    def test_every_failure_shows_the_unavailable_page_on_both_pages(self):
        for kind, failure in FAILURES.items():
            for path in ("/", "/athlete_of_the_month"):
                with self.subTest(kind=kind, path=path):
                    response, _ = self.get(path, failure)
                    html = response.get_data(as_text=True)
                    self.assertEqual(response.status_code, 503)
                    self.assertIn(UNAVAILABLE_TEXT, html)
                    self.assertIn('class="topnav"', html)
                    self.assertIn("css/app.css", html)
                    for leak in ("Ana Rodríguez", "Aún no hay datos", "data-podium", "Internal Server Error"):
                        self.assertNotIn(leak, html)
        self.strava.assert_not_called()
        self.cache_client.upload_blob.assert_not_called()

    def test_each_failure_logs_one_error_naming_the_kind_without_contents(self):
        for kind, failure in FAILURES.items():
            with self.subTest(kind=kind):
                _, output = self.get("/", failure)
                self.assertEqual(len(output), 1)
                self.assertIn(f"Leaderboard cache unavailable: {kind}", output[0])
                for content in ("Ana Rodríguez", "5234.6", "'x'"):
                    self.assertNotIn(content, output[0])

    def test_malformed_winners_keep_the_leaderboard_up(self):
        for bad in ({"monthly_leaders": [1]}, {"elevation_monthly_leaders": {"2026-08": 5}}):
            snapshot = dict(SNAPSHOT, **bad)
            with self.subTest(bad=bad):
                response, output = self.get("/", snapshot)
                html = response.get_data(as_text=True)
                self.assertEqual(response.status_code, 200)
                self.assertIn("Ana Rodríguez", html)
                sidebar = html.split('class="sidebar"')[1].split("</aside>")[0]
                self.assertIn("Los ganadores del mes no están disponibles en este momento.", sidebar)
                self.assertNotIn("María Castillo", sidebar)
                self.assertEqual(len(output), 1)
                self.assertIn("Leaderboard cache unavailable: invalid structure:", output[0])
                monthly, _ = self.get("/athlete_of_the_month", snapshot)
                self.assertEqual(monthly.status_code, 503)

    def test_first_run_and_empty_ranking_keep_the_empty_state(self):
        for snapshot in ({"last_updated": "N/A", "data": [], "monthly_leaders": {},
                          "elevation_monthly_leaders": {}}, {"last_updated": "N/A"}):
            with self.subTest(snapshot=snapshot):
                with patch("app.load_cached_data", return_value=snapshot):
                    response = self.client.get("/")
                self.assertEqual(response.status_code, 200)
                self.assertIn("Aún no hay datos del ranking", response.get_data(as_text=True))


def contrast_ratio(first, second):
    def luminance(color):
        channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        channels = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


class ThemeContrastTests(unittest.TestCase):
    TEXT_PAIRS = [
        ("text", "bg"), ("text", "surface"), ("text", "surface-2"),
        ("muted", "bg"), ("muted", "surface"), ("muted", "surface-2"),
        ("accent-text", "bg"), ("accent-text", "surface"), ("accent-text", "surface-2"),
        ("on-accent", "accent"), ("warn-text", "warn-bg"),
        ("pedestal-text", "pedestal-1"), ("pedestal-text", "pedestal-2"),
        ("pedestal-text", "pedestal-3"),
        *((f"tone-{i}-fg", f"tone-{i}-bg") for i in range(5)),
    ]
    # Non-text UI that conveys state: the selected metric and the focus ring.
    UI_PAIRS = [("accent", "surface"), ("accent-text", "bg"), ("accent-text", "surface")]

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "static", "css", "app.css"), encoding="utf-8") as css_file:
            cls.css = css_file.read()

    def tokens(self, selector):
        start = self.css.index(selector)
        block = self.css[start:self.css.index("}", start)]
        return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", block))

    def themes(self):
        return {
            "light": self.tokens(":root {"),
            "dark": self.tokens(':root[data-theme="dark"] {'),
        }

    def test_both_dark_theme_blocks_are_identical(self):
        self.assertEqual(
            self.tokens(':root[data-theme="dark"] {'),
            self.tokens(':root:not([data-theme="light"]) {'),
        )

    def test_text_pairs_meet_aa(self):
        for theme, tokens in self.themes().items():
            for text, background in self.TEXT_PAIRS:
                with self.subTest(theme=theme, pair=(text, background)):
                    self.assertGreaterEqual(contrast_ratio(tokens[text], tokens[background]), 4.5)

    def test_monthly_styles_use_theme_tokens_only(self):
        start = self.css.index("/* Monthly winners page (spec 004) */")
        block = self.css[start:self.css.index("/* Desktop */", start)]
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,6}\b", block), [])

    def test_state_indicators_meet_non_text_contrast(self):
        for theme, tokens in self.themes().items():
            for color, background in self.UI_PAIRS:
                with self.subTest(theme=theme, pair=(color, background)):
                    self.assertGreaterEqual(contrast_ratio(tokens[color], tokens[background]), 3)



# Web spec 009 / function spec 012: fixed-date challenges.
def challenge_snapshot(standings=None, **changes):
    challenge = {"id": "navidad-2026", "name": "Reto Navideño", "theme": "navidad",
                 "start": "2026-12-01", "end": "2026-12-31",
                 "standings": [] if standings is None else standings}
    challenge.update(changes)
    return dict(SNAPSHOT, challenges=[challenge])


CHALLENGE_ROWS = [
    {"rank": 1, "athlete_id": "1", "name": "Ana Rodríguez", "activities": 12,
     "distance": 640.25, "elevation": 5200, "photo_url": "https://example.test/ana.jpg"},
    {"rank": 2, "athlete_id": "2", "name": "Carlos Méndez", "activities": 1,
     "distance": 320.0, "elevation": 900, "photo_url": None},
]


def panama(year, month, day, hour=12):
    return datetime(year, month, day, hour, tzinfo=PANAMA)


class ChallengeViewTests(unittest.TestCase):
    CHALLENGE = challenge_snapshot(CHALLENGE_ROWS)["challenges"][0]

    def test_status_and_days_follow_panama_dates(self):
        cases = [
            (panama(2026, 11, 23), "upcoming", 8),
            (panama(2026, 11, 30, 23), "upcoming", 1),
            # 03:00 UTC on 1 December is still 30 November in Panama.
            (datetime(2026, 12, 1, 3, tzinfo=timezone.utc), "upcoming", 1),
            (panama(2026, 12, 1, 0), "active", 31),
            (panama(2026, 12, 31, 23), "active", 1),
            (panama(2027, 1, 1, 0), "finished", 0),
        ]
        for now, status, days in cases:
            with self.subTest(now=now):
                view = leaderboard_view.build_challenge(self.CHALLENGE, now)
                self.assertEqual((view["status"], view["days"]), (status, days))

    def test_view_model(self):
        view = leaderboard_view.build_challenge(self.CHALLENGE, panama(2026, 12, 10))
        self.assertEqual((view["name"], view["theme"], view["year"]), ("Reto Navideño", "navidad", 2026))
        self.assertEqual((view["start_label"], view["end_label"], view["total_days"]), ("1 dic", "31 dic", 31))
        self.assertEqual(view["leader"]["name"], "Ana Rodríguez")
        self.assertEqual(view["leader"]["strava_photo_url"], "https://example.test/ana.jpg")
        self.assertEqual(view["totals"], {"distance": 960.25, "activities": 13, "athletes": 2})
        self.assertEqual([a["pct_distance"] for a in view["athletes"]], [100, 50])

    def test_unknown_theme_is_ignored(self):
        challenge = dict(self.CHALLENGE, theme="<script>")
        self.assertIsNone(leaderboard_view.build_challenge(challenge, panama(2026, 12, 10))["theme"])

    def test_current_challenge_prefers_running_then_upcoming_then_finished(self):
        finished = dict(self.CHALLENGE, id="old", start="2026-10-01", end="2026-10-31")
        upcoming = dict(self.CHALLENGE, id="next", start="2026-12-20", end="2026-12-31")
        running = dict(self.CHALLENGE, id="now", start="2026-12-01", end="2026-12-15")
        pick = lambda challenges: leaderboard_view.current_challenge(
            {"challenges": challenges}, panama(2026, 12, 10))["id"]
        self.assertEqual(pick([finished, upcoming, running]), "now")
        self.assertEqual(pick([finished, upcoming]), "next")
        self.assertEqual(pick([finished]), "old")
        for snapshot in ({}, {"challenges": []}, None):
            with self.subTest(snapshot=snapshot):
                self.assertIsNone(leaderboard_view.current_challenge(snapshot, panama(2026, 12, 10)))

    def test_check_challenges(self):
        good = challenge_snapshot(CHALLENGE_ROWS)
        self.assertIsNone(leaderboard_view.check_challenges(good))
        self.assertIsNone(leaderboard_view.check_challenges(SNAPSHOT))
        row = CHALLENGE_ROWS[0]
        bad = {
            "challenges": "x",
            "challenges[0]": ["x"],
            "challenges[0].id": [dict(good["challenges"][0], id=" ")],
            "challenges[0].name": [dict(good["challenges"][0], name=None)],
            "challenges[0].dates": [dict(good["challenges"][0], start="12/01/2026")],
            "challenges[0].standings": [dict(good["challenges"][0], standings={})],
            "challenges[0].standings[0].name": [dict(good["challenges"][0], standings=[dict(row, name="")])],
            "challenges[0].standings[0].distance": [dict(good["challenges"][0], standings=[dict(row, distance="9")])],
            "challenges[0].standings[0].rank": [dict(good["challenges"][0], standings=[dict(row, rank=1.0)])],
        }
        for kind, challenges in bad.items():
            with self.subTest(kind=kind):
                self.assertEqual(leaderboard_view.check_challenges({"challenges": challenges}),
                                 f"invalid structure: {kind}")
        reversed_dates = dict(good["challenges"][0], start="2026-12-31", end="2026-12-01")
        self.assertEqual(leaderboard_view.check_challenges({"challenges": [reversed_dates]}),
                         "invalid structure: challenges[0].dates")


class ChallengePageTests(LeaderboardPageTests):
    """Page tests for web spec 009; inherits the shared page fixture."""

    def at(self, now):
        self.clock.now.return_value = now.astimezone(timezone.utc)

    def test_running_challenge_page(self):
        self.at(panama(2026, 12, 10))
        html = self.page(challenge_snapshot(CHALLENGE_ROWS), "/reto")
        self.assertIn('class="theme-navidad"', html)
        self.assertIn("Reto Navideño 2026", html)
        self.assertIn("Quedan 22 días", html)
        self.assertIn("Va ganando", html)
        leader = html.split('class="xmas-leader"', 1)[1].split("</section>")[0]
        self.assertIn("Ana Rodríguez", leader)
        self.assertIn("640.3", leader)
        rows = html.split('class="xmas-rows"', 1)[1].split("</ol>")[0]
        self.assertEqual(rows.count('class="xmas-row"'), 2)
        self.assertIn("1 rodada · 900 m", rows)
        self.assertIn("12 rodadas · 5,200 m", rows)
        self.assertIn('src="https://example.test/ana.jpg"', rows)
        self.assertIn('aria-current="page"', html.split('href="/reto"', 1)[1][:40])

    def test_upcoming_challenge_page(self):
        self.at(panama(2026, 11, 23))
        html = self.page(challenge_snapshot(), "/reto")
        self.assertIn("Empieza en 8 días", html)
        self.assertIn("¡Prepárate para pedalear!", html)
        self.assertNotIn('class="xmas-rows"', html)

    def test_finished_challenge_names_the_winner(self):
        self.at(panama(2027, 1, 3))
        html = self.page(challenge_snapshot(CHALLENGE_ROWS), "/reto")
        self.assertIn("Ganador del Reto Navideño", html)
        self.assertIn("Reto terminado", html)
        self.assertIn("km en 31 días", html)

    def test_page_without_challenges(self):
        html = self.page(SNAPSHOT, "/reto")
        self.assertIn("No hay retos por ahora", html)
        self.assertNotIn('href="/reto"', html)
        self.assertNotIn("tabbar--4", html)

    def test_malformed_challenges_make_the_page_unavailable(self):
        with patch("app.load_cached_data", return_value=dict(SNAPSHOT, challenges={})), \
             self.assertLogs(app.logger, "ERROR") as logs:
            response = self.client.get("/reto")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(logs.output, ["ERROR:app:Leaderboard cache unavailable: invalid structure: challenges"])

    def test_home_banner_and_menu_link(self):
        self.at(panama(2026, 12, 10))
        html = self.page(challenge_snapshot(CHALLENGE_ROWS))
        banner = html.split("data-challenge-banner>", 1)[1].split("</a>")[0]
        self.assertIn("Reto Navideño 2026", banner)
        self.assertIn("Va ganando Ana Rodríguez con 640.3 km", banner)
        self.assertIn("tabbar--4", html)
        self.assertIn("🎄 Reto Navideño", html)
        # The annual ranking is unchanged by the challenge.
        self.assertIn("5,234.6", html)

    def test_home_banner_before_and_after(self):
        self.at(panama(2026, 11, 23))
        self.assertIn("Empieza en 8 días.", self.page(challenge_snapshot()))
        self.at(panama(2027, 1, 3))
        self.assertIn("Ganador: Ana Rodríguez con 640.3 km", self.page(challenge_snapshot(CHALLENGE_ROWS)))

    def test_no_banner_without_challenges(self):
        html = self.page(SNAPSHOT)
        self.assertNotIn("data-challenge-banner", html)
        self.assertNotIn('href="/reto"', html)

    def test_malformed_challenges_hide_only_the_banner(self):
        with self.assertLogs(app.logger, "ERROR") as logs:
            html = self.page(dict(SNAPSHOT, challenges=[{"id": "x"}]))
        self.assertNotIn("data-challenge-banner", html)
        self.assertIn("Ana Rodríguez", html)
        self.assertEqual(logs.output, ["ERROR:app:Leaderboard cache unavailable: invalid structure: challenges[0].name"])

    def test_monthly_page_links_to_the_challenge(self):
        with patch("athlete_of_the_month.datetime") as clock:
            clock.now.return_value = panama(2026, 12, 10)
            html = self.page(challenge_snapshot(CHALLENGE_ROWS), "/athlete_of_the_month")
        self.assertIn('href="/reto"', html)

    def test_challenge_styles_use_theme_tokens_with_aa_contrast(self):
        with open(os.path.join(ROOT, "static", "css", "app.css"), encoding="utf-8") as css_file:
            css = css_file.read()
        start = css.index("/* Challenge page and banner (web spec 009)")
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,6}\b", css[start:css.index("/* Desktop */", start)]), [])
        themes = ThemeContrastTests()
        themes.css = css
        pairs = [("xmas-on-night", "xmas-night"), ("xmas-on-night", "xmas-night-2"),
                 ("xmas-soft-on-night", "xmas-night"), ("xmas-soft-on-night", "xmas-night-2"),
                 ("xmas-gold", "xmas-night"), ("xmas-on-gold", "xmas-gold"),
                 ("xmas-red", "surface"), ("xmas-green", "surface"), ("xmas-green", "surface-2")]
        for theme, tokens in themes.themes().items():
            for text, background in pairs:
                with self.subTest(theme=theme, pair=(text, background)):
                    self.assertGreaterEqual(contrast_ratio(tokens[text], tokens[background]), 4.5)


class PackagingTests(unittest.TestCase):
    def test_deploy_package_includes_runtime_files(self):
        with open(os.path.join(ROOT, ".github", "workflows", "main_bicipasieros.yml"),
                  encoding="utf-8") as workflow:
            text = workflow.read()
        block = text.split("zip -r release.zip", 1)[1].split("\n\n", 1)[0]
        packaged = {line.strip(" \\") for line in block.splitlines()} - {""}
        runtime = {name for name in os.listdir(ROOT)
                   if name.endswith(".py") and not name.startswith("test_")}
        self.assertLessEqual(runtime | {"requirements.txt", "templates", "static"}, packaged)

    def test_requirements_are_locked_with_hashes(self):
        # Spec 008: every installed package pinned and hash-verified.
        def requirements(name):
            with open(os.path.join(ROOT, name), encoding="utf-8") as handle:
                text = handle.read().replace("\\\n", " ")
            return [line.split("#", 1)[0].strip() for line in text.splitlines()
                    if line.split("#", 1)[0].strip()]

        locked = {}
        for line in requirements("requirements.txt"):
            with self.subTest(line=line[:60]):
                self.assertRegex(line, r"^[A-Za-z0-9._\[\]-]+==[^\s;]+")
                self.assertIn("--hash=sha256:", line)
            locked[re.split(r"[=\[;]", line, 1)[0].lower().replace("_", "-")] = line
        direct = {line.lower() for line in requirements("requirements-direct.txt")}
        self.assertEqual(direct, {"flask", "requests", "azure-storage-blob", "gunicorn", "certifi"})
        self.assertLessEqual(direct, set(locked))

    def test_static_files_referenced_by_templates_exist(self):
        templates = os.path.join(ROOT, "templates")
        referenced = set()
        for name in os.listdir(templates):
            with open(os.path.join(templates, name), encoding="utf-8") as template:
                referenced.update(re.findall(r"filename='([^']+)'", template.read()))
        self.assertTrue(referenced)
        for path in referenced:
            with self.subTest(path=path):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, "static", path)))


if __name__ == "__main__":
    unittest.main()
