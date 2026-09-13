import unittest
from unittest import mock

import enrich_steam_microtrailers
import steamgriddb


class SteamMatchingTests(unittest.TestCase):
    def test_parses_steam_store_url(self):
        self.assertEqual(
            steamgriddb.parse_steam_appid(
                "https://store.steampowered.com/app/765900/example/"
            ),
            "765900",
        )

    def test_parses_bare_steam_app_id(self):
        self.assertEqual(steamgriddb.parse_steam_appid("765900"), "765900")

    def test_numeric_sequel_does_not_match_title_without_number(self):
        candidates = [
            {"id": 210098, "name": "Street Fighter X Tekken: 10 Gem Pack"},
        ]
        self.assertIsNone(steamgriddb.best_match("Tekken 6", candidates))

    def test_numeric_sequel_matches_same_number(self):
        candidates = [
            {"id": 123, "name": "Example Fighter 5"},
            {"id": 456, "name": "Example Fighter 6"},
        ]
        self.assertEqual(
            steamgriddb.best_match("Example Fighter 6", candidates)["id"], 456
        )

    def test_cross_store_trailer_requires_same_title(self):
        self.assertTrue(
            steamgriddb.is_exact_game_title("Along the Edge", "Along the Edge")
        )
        self.assertFalse(
            steamgriddb.is_exact_game_title(
                "Tekken 6", "Street Fighter X Tekken: 10 Gem Pack"
            )
        )

    @mock.patch("steamgriddb.json.load")
    @mock.patch("steamgriddb.urllib.request.urlopen")
    def test_screenshot_request_uses_us_catalog(self, urlopen, load):
        urlopen.return_value.__enter__.return_value = mock.Mock()
        load.return_value = {"3920160": {"success": True, "data": {}}}
        self.assertEqual(steamgriddb.fetch_steam_screenshots("3920160"), [])
        request = urlopen.call_args.args[0]
        self.assertIn("appids=3920160", request.full_url)
        self.assertIn("cc=US", request.full_url)
        self.assertIn("l=english", request.full_url)

    @mock.patch("enrich_steam_microtrailers.request_bytes")
    def test_trailer_request_uses_us_catalog(self, request_bytes):
        request_bytes.return_value = (b'{"3920160":{"success":false}}', "application/json")
        self.assertIsNone(enrich_steam_microtrailers.fetch_store_data("3920160"))
        url = request_bytes.call_args.args[0]
        self.assertIn("appids=3920160", url)
        self.assertIn("cc=US", url)
        self.assertIn("l=english", url)


if __name__ == "__main__":
    unittest.main()
