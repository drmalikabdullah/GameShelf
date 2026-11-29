import unittest
from pathlib import Path

import merge_switch_roms


class SwitchMergeTests(unittest.TestCase):
    def test_update_maps_to_application(self):
        self.assertEqual(merge_switch_roms.base_id("0100F7E00C70E800"), "0100F7E00C70E000")

    def test_dlc_maps_to_application(self):
        self.assertEqual(merge_switch_roms.base_id("0100F7E00C70F005"), "0100F7E00C70E000")

    def test_highest_numeric_version_is_detected(self):
        self.assertEqual(
            merge_switch_roms.package_version(Path("Game [0100000000000800][v327680][US].nsp")),
            327680,
        )


if __name__ == "__main__":
    unittest.main()
