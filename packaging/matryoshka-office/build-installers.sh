#!/bin/sh
# Собирает .deb, установщик Windows и APK Android в каталог dist.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
VER=$(sed -n 's/__version__ = "\(.*\)"/\1/p' "$HERE/matryoshka_office/__init__.py")
OUT=${1:-$HERE/dist}
mkdir -p "$OUT"
"$HERE/build-deb.sh" "$OUT"
"$HERE/build-windows.sh" "$OUT"
"$HERE/build-android.sh" "$OUT"
(
  cd "$OUT"
  sha256sum \
    "matryoshka-office_${VER}_all.deb" \
    "matryoshka-office-${VER}-setup.exe" \
    "matryoshka-office-${VER}.apk" \
    > "matryoshka-office-${VER}.sha256"
)
echo "$OUT/matryoshka-office-${VER}.sha256"
