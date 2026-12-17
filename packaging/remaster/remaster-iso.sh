#!/bin/bash
set -euo pipefail
cmd=${1:-}; W=${W:-/var/tmp/matryoshka-remaster}
case "$cmd" in
  unpack)
    ISO=$2; mkdir -p "$W"
    xorriso -osirrox on -indev "$ISO" -extract /live/filesystem.squashfs "$W/fs.squashfs" -extract /sha256sum.txt "$W/sha256sum.txt" -extract /.disk/info "$W/disk-info" >/dev/null 2>&1
    chmod u+w "$W/sha256sum.txt" "$W/disk-info"
    sudo unsquashfs -q -d "$W/root" "$W/fs.squashfs" >/dev/null
    rm -f "$W/fs.squashfs"
    ;;
  apply)
    INC=$2; shift 2
    for m in proc sys dev dev/pts; do sudo mount --bind /$m "$W/root/$m"; done
    trap 'for m in dev/pts dev sys proc; do sudo umount "$W/root/$m"; done' EXIT
    for d in "$@"; do sudo cp "$d" "$W/root/tmp/"; sudo chroot "$W/root" env DEBIAN_FRONTEND=noninteractive dpkg -i "/tmp/$(basename "$d")"; sudo rm -f "$W/root/tmp/$(basename "$d")"; done
    sudo rsync -rlK --chown=root:root --perms --omit-dir-times "$INC/" "$W/root/"
    sudo find "$W/root/usr/lib" -name __pycache__ -path '*matryoshka*' -prune -exec rm -rf {} +
    ;;
  pack)
    OLD=$2; NEW=$3; V=$4
    echo "$V" | sudo tee "$W/root/etc/matryoshka-version" >/dev/null
    rm -f "$W/filesystem.packages"
    sudo chroot "$W/root" dpkg-query -W -f='${Package}\t${Version}\n' > "$W/filesystem.packages"
    [ -f "$W/new.squashfs" ] || sudo mksquashfs "$W/root" "$W/new.squashfs" -comp xz -b 131072 -noappend -no-progress
    sed -i "s/^Matryoshka [0-9.]* /Matryoshka $V /" "$W/disk-info"
    s=$(sha256sum "$W/new.squashfs" | cut -d' ' -f1); p=$(sha256sum "$W/filesystem.packages" | cut -d' ' -f1); i=$(sha256sum "$W/disk-info" | cut -d' ' -f1)
    sed -i -e "s#^[0-9a-f]*  ./live/filesystem.squashfs\$#$s  ./live/filesystem.squashfs#" -e "s#^[0-9a-f]*  ./live/filesystem.packages\$#$p  ./live/filesystem.packages#" -e "s#^[0-9a-f]*  ./.disk/info\$#$i  ./.disk/info#" "$W/sha256sum.txt"
    rm -f "$NEW"
    xorriso -indev "$OLD" -outdev "$NEW" -boot_image any replay \
      -update "$W/new.squashfs" /live/filesystem.squashfs \
      -update "$W/filesystem.packages" /live/filesystem.packages \
      -update "$W/disk-info" /.disk/info \
      -update "$W/sha256sum.txt" /sha256sum.txt
    ;;
  *) echo "remaster-iso.sh unpack OLD.iso | apply INCLUDES DEB... | pack OLD.iso NEW.iso VERSION   (W=workdir)"; exit 2 ;;
esac
