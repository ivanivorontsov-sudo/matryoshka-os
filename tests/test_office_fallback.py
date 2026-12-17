# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only

import os
import subprocess
import tempfile
import unittest

SCRIPT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "config", "includes.chroot_after_packages", "usr", "local", "bin", "matryoshka-office"))


class OfficeFallback(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.log = os.path.join(self.dir, "log")
        for name, body in (("kdialog", 'echo "kdialog $*" >> "$LOG"\nexit "${KD_RC:-0}"\n'), ("libreoffice", 'echo "libreoffice $*" >> "$LOG"\n')):
            path = os.path.join(self.dir, name)
            with open(path, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\n" + body)
            os.chmod(path, 0o755)
        for name in ("matryoshka-office", "matryoshka-pismo", "matryoshka-tablitsy", "matryoshka-prezentacii"):
            os.symlink(SCRIPT, os.path.join(self.dir, name))

    def run_office(self, name, args, real, **extra):
        env = dict(os.environ, PATH=self.dir + ":" + os.environ.get("PATH", "/usr/bin:/bin"), LOG=self.log, DISPLAY=":0", MATRYOSHKA_OFFICE_BIN=real)
        env.update(extra)
        rc = subprocess.run([os.path.join(self.dir, name), *args], env=env, capture_output=True, text=True).returncode
        lines = open(self.log, encoding="utf-8").read().splitlines() if os.path.exists(self.log) else []
        return rc, lines

    def test_success_does_not_touch_libreoffice(self):
        rc, lines = self.run_office("matryoshka-office", ["a.docx"], "/bin/true")
        self.assertEqual(rc, 0)
        self.assertEqual(lines, [])

    def test_failure_offers_libreoffice_with_same_file(self):
        rc, lines = self.run_office("matryoshka-tablitsy", ["a.xlsx"], "/bin/false")
        self.assertEqual(rc, 0)
        self.assertTrue(lines[0].startswith("kdialog"))
        self.assertEqual(lines[-1], "libreoffice --calc a.xlsx")

    def test_writer_and_impress_modes(self):
        self.run_office("matryoshka-pismo", ["a.docx"], "/bin/false")
        self.run_office("matryoshka-prezentacii", ["a.pptx"], "/bin/false")
        lines = open(self.log, encoding="utf-8").read().splitlines()
        self.assertIn("libreoffice --writer a.docx", lines)
        self.assertIn("libreoffice --impress a.pptx", lines)

    def test_refusal_keeps_exit_code(self):
        rc, lines = self.run_office("matryoshka-office", ["a.docx"], "/bin/false", KD_RC="1")
        self.assertEqual(rc, 1)
        self.assertFalse(any(x.startswith("libreoffice") for x in lines))

    def test_missing_program_offers_libreoffice(self):
        rc, lines = self.run_office("matryoshka-office", ["a.docx"], os.path.join(self.dir, "nope"))
        self.assertEqual(lines[-1], "libreoffice a.docx")

    def test_options_go_straight_to_office(self):
        rc, lines = self.run_office("matryoshka-office", ["--kind", "pismo"], "/bin/false")
        self.assertEqual(rc, 1)
        self.assertEqual(lines, [])

    def test_without_screen_only_hint(self):
        rc, lines = self.run_office("matryoshka-office", ["a.docx"], "/bin/false", DISPLAY="", WAYLAND_DISPLAY="")
        self.assertEqual(rc, 1)
        self.assertEqual(lines, [])


if __name__ == "__main__":
    unittest.main()
