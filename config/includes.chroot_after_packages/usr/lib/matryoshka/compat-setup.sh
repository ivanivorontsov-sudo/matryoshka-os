#!/bin/sh
D=/opt/matryoshka/compat/darling-debs
S=/var/lib/matryoshka/compat
mkdir -p $S
X11SRC=/opt/matryoshka/compat/darling-x11/X11
X11DST=/usr/libexec/darling/System/Library/Frameworks/AppKit.framework/Versions/C/Resources/Backends/X11.backend/Contents/MacOS/X11
OGLSRC=/opt/matryoshka/compat/darling-opengl/OpenGL
OGLDST=/usr/libexec/darling/System/Library/Frameworks/OpenGL.framework/Versions/A/OpenGL
apply_x11() {
  [ -f "$X11SRC" ] || return 0
  [ -d "$(dirname "$X11DST")" ] || return 0
  cmp -s "$X11SRC" "$X11DST" 2>/dev/null && return 0
  install -m 755 "$X11SRC" "$X11DST"
}
apply_opengl() {
  [ -f "$OGLSRC" ] || return 0
  [ -d "$(dirname "$OGLDST")" ] || return 0
  cmp -s "$OGLSRC" "$OGLDST" 2>/dev/null && return 0
  install -m 755 "$OGLSRC" "$OGLDST"
}
apply_x11 || true
apply_opengl || true
for f in /opt/matryoshka/compat/touchhle/touchHLE /opt/matryoshka/compat/pockethle/pockethle /opt/matryoshka/compat/pockethle/pockethle-gui /opt/matryoshka/compat/eka2l1/eka2l1_qt /opt/matryoshka/compat/freej2me/runtime/bin/java /opt/matryoshka/compat/inferno/inferno-aarch64; do [ -f "$f" ] && chmod 755 "$f"; done
P=""
for p in libsdl2-2.0-0 libopenal1 libqt6multimedia6 libqt6svg6 libqt6opengl6 libqt6openglwidgets6 libmd4c0 libnotify4 libglu1-mesa libfuse2t64 libyuv0 liblzfse1 libtasn1-6 libslirp0 libsndio7.0 libduktape207 libwxgtk3.2-1t64 libgmp10 mesa-vulkan-drivers; do dpkg -s "$p" >/dev/null 2>&1 || P="$P $p"; done
if [ -d $D ] && ls $D/*.deb >/dev/null 2>&1; then
  want=$(cat $D/VERSION 2>/dev/null)
  have=$(dpkg-query -W -f='${Version}' darling 2>/dev/null)
  [ -n "$want" ] && [ "$have" = "$want" ] || P="$P $D/*.deb"
fi
if [ -z "$P" ]; then
  if apply_x11 && apply_opengl; then rm -f $S/pending; exit 0; fi
  touch $S/pending
  exit 0
fi
touch $S/pending
grep -qw boot=live /proc/cmdline && exit 0
nmcli -t networking 2>/dev/null | grep -q enabled || exit 0
timeout 240 apt-get -qq -o DPkg::Lock::Timeout=120 update >/dev/null 2>&1
if DEBIAN_FRONTEND=noninteractive timeout 3600 apt-get install -y -o DPkg::Lock::Timeout=300 --no-install-recommends $P >> $S/setup.log 2>&1; then
  apply_x11 || true
  apply_opengl || true
  rm -f $S/pending
  echo "$(date -Is) готово:$P" >> $S/setup.log
else
  echo "$(date -Is) не удалось, повторю при следующем подключении:$P" >> $S/setup.log
fi
exit 0
