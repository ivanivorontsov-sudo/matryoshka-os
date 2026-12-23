#!/bin/sh
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
VER=$(sed -n 's/__version__ = "\(.*\)"/\1/p' "$HERE/matryoshka_office/__init__.py")
OUT=${1:-$HERE/dist}
WIN="$HERE/windows"
VENV=${OFFICE_PACK_VENV:-/workspace/office-pack-venv}
PY="${VENV}/bin/python"
PIP="${VENV}/bin/pip"
if [ ! -x "$PY" ]; then
  python3 -m venv "$VENV"
  PY="${VENV}/bin/python"
  PIP="${VENV}/bin/pip"
  "$PIP" install -U pip
  "$PIP" install pynsist
fi
command -v makensis >/dev/null || { echo "нужен пакет nsis (makensis)" >&2; exit 1; }
WHEELS="$WIN/wheels"
rm -rf "$WHEELS"
mkdir -p "$WHEELS"
PKGS="PyQt6 PyQt6-Qt6 PyQt6-sip PyQt6-WebEngine PyQt6-WebEngine-Qt6 certifi python-docx openpyxl python-pptx==1.0.2 XlsxWriter==3.3.1 lxml formulas==1.3.4 schedula==1.6.15 numpy scipy numpy-financial==1.0.0 Pillow reportlab olefile xlrd xlwt oletools==0.60.2 pyparsing pcodedmp==1.2.6 colorclass==2.2.2 msoffcrypto-tool==6.1.0 cryptography cffi pycparser python-dateutil regex tqdm et-xmlfile typing_extensions defusedxml six chardet charset-normalizer pytz tzdata colorama click easygui"
"$PIP" download --dest "$WHEELS" --platform win_amd64 --python-version 312 --implementation cp --abi cp312 --only-binary=:all: $PKGS
"$PIP" wheel odfpy -w "$WHEELS"
LIST=$(WHEELS="$WHEELS" "$PY" - <<'PY'
import os, pathlib
from email.parser import Parser
from zipfile import ZipFile
seen = {}
for path in sorted(pathlib.Path(os.environ["WHEELS"]).glob("*.whl")):
    with ZipFile(path) as zf:
        names = [n for n in zf.namelist() if n.endswith(".dist-info/METADATA")]
        if not names:
            continue
        meta = Parser().parsestr(zf.read(names[0]).decode("utf-8", "replace"))
        name, ver = meta.get("Name"), meta.get("Version")
        if name and ver:
            seen[name] = ver
for name in sorted(seen, key=str.lower):
    print("%s==%s" % (name, seen[name]))
PY
)
WHEEL_BLOCK=$(printf '%s\n' "$LIST" | sed 's/^/    /')
LICENSE="$HERE/../../LICENSE"
if [ ! -f "$LICENSE" ]; then
  LICENSE="$HERE/../../../../LICENSE"
fi
cp "$LICENSE" "$WIN/LICENSE"
"$PY" - "$WIN/installer.cfg.in" "$WIN/installer.cfg" "$VER" "$LIST" <<'PY'
import sys
src, dst, ver, lst = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
text = open(src, encoding="utf-8").read().replace("VERSION", ver)
block = "\n".join("    " + line for line in lst.splitlines() if line.strip())
text = text.replace("WHEELS", block)
open(dst, "w", encoding="utf-8").write(text)
PY
export PYTHONPATH="$HERE${PYTHONPATH:+:$PYTHONPATH}"
(
  cd "$WIN"
  "$PY" -m nsist --no-makensis installer.cfg
  rm -f build/pkgs/reportlab/fonts/_a______.* build/pkgs/reportlab/fonts/_ab_____.* build/pkgs/reportlab/fonts/_abi____.* build/pkgs/reportlab/fonts/_ai_____.* build/pkgs/reportlab/fonts/_eb_____.* build/pkgs/reportlab/fonts/_ebi____.* build/pkgs/reportlab/fonts/_ei_____.* build/pkgs/reportlab/fonts/_er_____.* build/pkgs/reportlab/fonts/cob_____.* build/pkgs/reportlab/fonts/cobo____.* build/pkgs/reportlab/fonts/com_____.* build/pkgs/reportlab/fonts/coo_____.* build/pkgs/reportlab/fonts/sy______.* build/pkgs/reportlab/fonts/zd______.* build/pkgs/reportlab/fonts/zx______.* build/pkgs/reportlab/fonts/zy______.*
  "$PY" set_exe_icon.py matryoshka-office.ico build/bin/*.exe
  makensis build/installer.nsi
)
mkdir -p "$OUT"
cp "$WIN/build/matryoshka-office-${VER}-setup.exe" "$OUT/"
echo "$OUT/matryoshka-office-${VER}-setup.exe"
