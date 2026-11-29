import tempfile
import unittest
from pathlib import Path

import sync_switch
import organize_switch_roms


class SwitchSyncTests(unittest.TestCase):
    def test_windows_folder_names_remove_colons(self):
        self.assertEqual(
            organize_switch_roms.safe_folder_name("Marvel Ultimate Alliance 3: The Black Order"),
            "Marvel Ultimate Alliance 3 - The Black Order",
        )
        self.assertEqual(
            organize_switch_roms.safe_folder_name("NieR:Automata The End of YoRHa Edition"),
            "NieR - Automata The End of YoRHa Edition",
        )
    def test_update_title_id_maps_to_base_game(self):
        self.assertEqual(sync_switch.base_id_for_content("01006A800016E800"), "01006A800016E000")

    def test_dlc_title_id_maps_to_base_game(self):
        self.assertEqual(sync_switch.base_id_for_content("01006A800016F00C"), "01006A800016E000")

    def test_totk_alias_uses_full_title(self):
        self.assertEqual(
            sync_switch.clean_base_title(Path("TOTK [0100F2C0115B6000][v0].xci")),
            "The Legend of Zelda: Tears of the Kingdom",
        )

    def test_system_archives_are_not_packages(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Firmware 20.0.1.zip").write_bytes(b"firmware")
            games, unmatched = sync_switch.scan_packages(root)
            self.assertEqual(games, [])
            self.assertEqual(unmatched, [])

    def test_organized_game_folder_is_scanned(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base = root / "Mario Tennis Aces" / "Base Game"
            update = root / "Mario Tennis Aces" / "Updates"
            base.mkdir(parents=True)
            update.mkdir(parents=True)
            (base / "Mario Tennis Aces [0100BDE00862A000][v0].nsp").write_bytes(b"base")
            (update / "Mario Tennis Aces [0100BDE00862A800][v786432].nsp").write_bytes(b"update")
            games, unmatched = sync_switch.scan_packages(root)
            self.assertEqual(games[0]["title"], "Mario Tennis Aces")
            self.assertEqual(games[0]["content"][0][0], "patch")
            self.assertEqual(unmatched, [])

    def test_smash_dlc_attaches_to_smash_base(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Super Smash Bros Ultimate [01006A800016E000][v0].nsp").write_bytes(b"base")
            content = root / "updates_dlcs"
            content.mkdir()
            (content / "Super Smash Bros Ultimate [Challenger Pack 11] [01006A800016F00C][v0].nsp").write_bytes(b"dlc")
            games, unmatched = sync_switch.scan_packages(root)
            self.assertEqual(len(games), 1)
            self.assertEqual(len(games[0]["content"]), 1)
            self.assertEqual(games[0]["content"][0][0], "dlc")
            self.assertEqual(unmatched, [])


if __name__ == "__main__":
    unittest.main()
