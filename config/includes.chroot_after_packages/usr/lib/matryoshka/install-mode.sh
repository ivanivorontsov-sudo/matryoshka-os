#!/bin/sh
tr ' ' '\n' < "${MATRYOSHKA_CMDLINE:-/proc/cmdline}" | grep -qx 'matryoshka.install=1' || exit 0
src=$(findmnt -no SOURCE /run/live/medium 2>/dev/null)
fs=$(findmnt -no FSTYPE /run/live/medium 2>/dev/null)
if [ -b "$src" ] && [ "$fs" != tmpfs ]; then
  kdialog --title "Установка Матрёшки" --error "Установщик Calamares работает только если система загружена в память. Добавьте к параметрам загрузки toram или выберите в меню загрузки «Установка на диск (система копируется в память)»."
  exit 1
fi
exec calamares-install-debian
