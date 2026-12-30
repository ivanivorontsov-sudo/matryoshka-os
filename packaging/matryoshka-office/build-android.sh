#!/bin/sh
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
VER=$(sed -n 's/__version__ = "\(.*\)"/\1/p' "$HERE/matryoshka_office/__init__.py")
OUT=${1:-$HERE/dist}
APP="$HERE/android"
if [ ! -d "${ANDROID_HOME:-}/platforms" ]; then
  if [ -d /home/box/android-sdk/platforms ]; then
    ANDROID_HOME=/home/box/android-sdk
  elif [ -d "$HOME/android-sdk/platforms" ]; then
    ANDROID_HOME="$HOME/android-sdk"
  fi
fi
export ANDROID_HOME="${ANDROID_HOME:-}"
export ANDROID_SDK_ROOT="$ANDROID_HOME"
if [ ! -d "$ANDROID_HOME/platforms" ]; then
  echo "не найден Android SDK (нужен каталог platforms)" >&2
  exit 1
fi
if [ ! -x "${JAVA_HOME:-}/bin/java" ]; then
  if [ -x /usr/lib/jvm/java-21-openjdk-amd64/bin/java ]; then
    JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64
  elif [ -x /usr/lib/jvm/default-java/bin/java ]; then
    JAVA_HOME=/usr/lib/jvm/default-java
  fi
fi
export JAVA_HOME="${JAVA_HOME:-}"
printf 'sdk.dir=%s\n' "$ANDROID_HOME" > "$APP/local.properties"
SRC="$APP/app/src/main/python/matryoshka_office"
rm -rf "$APP/app/src/main/python"
mkdir -p "$SRC"
cp "$HERE"/matryoshka_office/*.py "$SRC/"
mkdir -p "$SRC/fonts/licenses" "$APP/app/src/main/assets/www/fonts/licenses"
cp "$HERE"/matryoshka_office/fonts/*.ttf "$SRC/fonts/"
cp "$HERE"/matryoshka_office/fonts/licenses/*.txt "$SRC/fonts/licenses/"
cp "$HERE"/matryoshka_office/fonts/*.ttf "$APP/app/src/main/assets/www/fonts/"
cp "$HERE"/matryoshka_office/fonts/licenses/*.txt "$APP/app/src/main/assets/www/fonts/licenses/"
mkdir -p "$APP/app/src/main/assets/www/licenses"
cp "$HERE/THIRD-PARTY.md" "$APP/app/src/main/assets/www/licenses/THIRD-PARTY.md"
cp "$HERE/windows/LICENSE" "$APP/app/src/main/assets/www/licenses/LICENSE"
VENV_PIP=${OFFICE_PACK_VENV:-/workspace/office-pack-venv}/bin/pip
if [ ! -x "$VENV_PIP" ]; then
  VENV_PIP="python3 -m pip"
fi
$VENV_PIP install --target "$APP/app/src/main/python" --upgrade --no-deps odfpy
rm -rf "$APP/app/src/main/python/"*.dist-info "$APP/app/src/main/python/bin"
KS="$APP/app/debug-office.keystore"
if [ ! -f "$KS" ]; then
  keytool -genkeypair -keystore "$KS" -alias office -storepass android -keypass android \
    -dname "CN=Matryoshka Office, OU=Matryoshka, O=Ivan Vorontsov, L=Vladivostok, C=RU" \
    -keyalg RSA -keysize 2048 -validity 10000
fi
GRADLE_BIN=${GRADLE_BIN:-}
if [ -z "$GRADLE_BIN" ] && [ -x "$APP/gradlew" ]; then
  GRADLE_BIN="$APP/gradlew"
fi
if [ -z "$GRADLE_BIN" ]; then
  CANDIDATE=$(ls -d /home/box/.gradle/wrapper/dists/gradle-8.9-bin/*/gradle-8.9/bin/gradle 2>/dev/null | head -n1 || true)
  if [ -n "$CANDIDATE" ]; then
    GRADLE_BIN=$CANDIDATE
  fi
fi
if [ -z "$GRADLE_BIN" ]; then
  command -v gradle >/dev/null && GRADLE_BIN=gradle
fi
if [ -z "$GRADLE_BIN" ]; then
  echo "нужен Gradle 8.9" >&2
  exit 1
fi
(
  cd "$APP"
  "$GRADLE_BIN" :app:assembleRelease --no-daemon
)
APK=$(ls "$APP/app/build/outputs/apk/release/"*.apk | head -n1)
mkdir -p "$OUT"
DEST="$OUT/matryoshka-office-${VER}.apk"
cp "$APK" "$DEST"
echo "$DEST"
