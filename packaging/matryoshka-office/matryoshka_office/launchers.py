# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Точки входа ярлыков «Письмо», «Таблицы» и «Презентации»."""

import sys


def _run(program):
    from .ui import launch
    sys.exit(launch([program, *sys.argv[1:]]))


def pismo():
    _run("matryoshka-pismo")


def tablitsy():
    _run("matryoshka-tablitsy")


def prezentacii():
    _run("matryoshka-prezentacii")
