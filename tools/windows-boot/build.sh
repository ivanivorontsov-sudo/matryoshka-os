#!/bin/sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out="$here/out"
mkdir -p "$out"
grubdir=/usr/lib/grub/i386-pc
mods="biosdisk part_msdos part_gpt ntfs ntfscomp fat iso9660 loopback search search_fs_file configfile normal linux echo test sleep font gfxterm all_video vbe vga video_bochs video_cirrus reboot halt minicmd ls cat gzio"
grub-mkimage -O i386-pc -d "$grubdir" -c "$here/grub/early.cfg" -p /Matryoshka -o "$out/core.img" $mods
cat "$grubdir/lnxboot.img" "$out/core.img" > "$out/g2ldr"
cp "$grubdir/g2ldr.mbr" "$out/g2ldr.mbr"
dpkg-query -W -f='${Package} ${Version}\n' grub-pc-bin grub-common > "$out/grub-version.txt" 2>/dev/null || true
cd "$here/src"
x86_64-w64-mingw32-windres -O coff -o "$out/app.res" app.rc
x86_64-w64-mingw32-gcc -std=c99 -O2 -Wall -Wextra -municode -mwindows -finput-charset=UTF-8 -fexec-charset=UTF-8 -static -s -o "$out/MatryoshkaBoot.exe" main.c core.c "$out/app.res" -lcomctl32 -lshell32 -lole32 -luuid -ladvapi32
(cd "$out" && sha256sum MatryoshkaBoot.exe > MatryoshkaBoot.exe.sha256)
ls -la "$out/MatryoshkaBoot.exe"
