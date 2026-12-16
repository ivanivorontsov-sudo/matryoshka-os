# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only

import os
import runpy
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..", "config", "includes.chroot_after_packages", "usr", "local", "bin", "matryoshka-night")


class NightLight(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        os.environ["HOME"] = self.home
        os.environ.pop("DBUS_SESSION_BUS_ADDRESS", None)
        self.ns = runpy.run_path(ROOT)

    def test_first_apply_warms_evenings_only(self):
        self.assertEqual(self.ns["main"](["matryoshka-night", "apply"]), 0)
        text = open(os.path.join(self.home, ".config", "kwinrc"), encoding="utf-8").read()
        self.assertIn("[NightColor]", text)
        self.assertIn("Active=true", text)
        self.assertIn("Mode=Timings", text)
        self.assertIn("EveningBeginFixed=2100", text)
        self.assertIn("MorningBeginFixed=0700", text)
        self.assertIn("NightTemperature=4000", text)

    def test_toggle_off_keeps_other_kwin_settings(self):
        path = os.path.join(self.home, ".config", "kwinrc")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("[Compositing]\nEnabled=true\n\n")
        self.assertEqual(self.ns["main"](["matryoshka-night", "off"]), 0)
        text = open(path, encoding="utf-8").read()
        self.assertIn("[Compositing]", text)
        self.assertIn("Enabled=true", text)
        self.assertIn("Active=false", text)
        self.assertEqual(self.ns["main"](["matryoshka-night", "toggle"]), 0)
        self.assertIn("Active=true", open(path, encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
