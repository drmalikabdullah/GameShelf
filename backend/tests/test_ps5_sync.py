import tempfile
import unittest
from pathlib import Path

import sync_ps5


class Ps5FolderParsingTests(unittest.TestCase):
    def test_ppsa_folder_uses_clean_known_title(self):
        title_id, title = sync_ps5.game_from_folder(
            Path("PPSA29343-[Beast of Reincarnation Digital Deluxe Editio]")
        )
        self.assertEqual(title_id, "PPSA29343")
        self.assertEqual(title, "Beast of Reincarnation Digital Deluxe Edition")

    def test_plain_folder_name_is_preserved(self):
        title_id, title = sync_ps5.game_from_folder(Path("Werewolf The Apocalypse"))
        self.assertIsNone(title_id)
        self.assertEqual(title, "Werewolf The Apocalypse")

    def test_title_before_ppsa_id_is_supported(self):
        title_id, title = sync_ps5.game_from_folder(Path("Judgment-PPSA02740"))
        self.assertEqual(title_id, "PPSA02740")
        self.assertEqual(title, "Judgment")

    def test_space_separated_ppsa_id_is_supported(self):
        title_id, title = sync_ps5.game_from_folder(Path("PPSA31291 TEKKEN 3"))
        self.assertEqual(title_id, "PPSA31291")
        self.assertEqual(title, "Tekken 3")

    def test_current_loose_package_ids_use_clean_titles(self):
        cases = {
            "AI Limit-PPSA27366": "AI LIMIT",
            "Black Myth Wukong-PPSA23226": "Black Myth: Wukong",
            "Grand Theft Auto VI [PPSA38500] [v01.002]": "Grand Theft Auto VI",
            "Lost Judgment-PPSA03774": "Lost Judgment",
        }
        for folder, expected in cases.items():
            with self.subTest(folder=folder):
                _title_id, title = sync_ps5.game_from_folder(Path(folder))
                self.assertEqual(title, expected)

    def test_folder_name_alias_uses_display_punctuation(self):
        title_id, title = sync_ps5.game_from_folder(Path("Onimusha Way of the Sword"))
        self.assertIsNone(title_id)
        self.assertEqual(title, "Onimusha: Way of the Sword")

    def test_tekken_tag_folder_uses_full_game_title(self):
        title_id, title = sync_ps5.game_from_folder(Path("Tekken Tag"))
        self.assertIsNone(title_id)
        self.assertEqual(title, "Tekken Tag Tournament")

    def test_folder_size_totals_nested_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "one.bin").write_bytes(b"1234")
            (root / "nested").mkdir()
            (root / "nested" / "two.bin").write_bytes(b"123456")
            self.assertEqual(sync_ps5.folder_size(root), 10)

    def test_known_ps5_title_ids_have_verified_steam_media_sources(self):
        self.assertEqual(sync_ps5.STEAM_APP_IDS["PPSA01467"], "1817070")
        self.assertEqual(sync_ps5.STEAM_APP_IDS["PPSA10737"], "424840")
        self.assertEqual(sync_ps5.STEAM_APP_IDS["Werewolf The Apocalypse"], "679110")
        self.assertEqual(sync_ps5.STEAM_APP_IDS["PPSA29934"], "3219030")
        self.assertEqual(sync_ps5.STEAM_APP_IDS["PPSA27366"], "2407270")
        self.assertEqual(sync_ps5.STEAM_APP_IDS["Tekken 7"], "389730")
