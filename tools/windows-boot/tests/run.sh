#!/bin/sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cc -std=c99 -D_FILE_OFFSET_BITS=64 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -O2 -o "$work/test_core" "$here/test_core.c" "$here/../src/core.c"
mkdir -p "$work/join" "$work/isoroot/EFI/boot" "$work/isoroot/boot/grub"
head -c 3000000 /dev/urandom > "$work/join/matryoshka-os-9.9.9-amd64.iso"
split -b 1100000 -d -a 2 "$work/join/matryoshka-os-9.9.9-amd64.iso" "$work/join/matryoshka-os-9.9.9-amd64.iso.part"
(cd "$work/join" && sha256sum matryoshka-os-9.9.9-amd64.iso matryoshka-os-9.9.9-amd64.iso.part* > SHA256SUMS)
printf 'MZ%01000d' 0 > "$work/isoroot/EFI/boot/bootx64.efi"
printf 'MZ%01000d' 1 > "$work/isoroot/EFI/boot/grubx64.efi"
cp "$here/sample-grub.cfg" "$work/isoroot/boot/grub/grub.cfg"
xorriso -as mkisofs -quiet -R -J -V TEST -o "$work/test.iso" "$work/isoroot" 2>/dev/null
"$work/test_core" "$work/join" "$work/test.iso" "$@"
