#include "../src/core.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int rd(void *c, uint64_t off, void *buf, size_t len)
{
    FILE *f = (FILE *)c;
    if (fseeko(f, (off_t)off, SEEK_SET)) return 1;
    return fread(buf, 1, len, f) == len ? 0 : 1;
}

int main(int argc, char **argv)
{
    FILE *f;
    uint64_t off, sz;
    char *cfg, out[16384];
    mb_entry live, inst;
    if (argc < 4) { fprintf(stderr, "usage: mkcfg ISO REL live|install\n"); return 2; }
    f = fopen(argv[1], "rb");
    if (!f || !mb_iso_find(rd, f, "/boot/grub/grub.cfg", &off, &sz)) return 1;
    cfg = (char *)malloc(sz + 1);
    if (rd(f, off, cfg, sz)) return 1;
    cfg[sz] = 0;
    if (mb_cfg_extract(cfg, &live, &inst) != 3) return 1;
    inst = live;
    if (!mb_entry_finish(&live, argv[2], 0) || !mb_entry_finish(&inst, argv[2], 1)) return 1;
    if (!mb_grub_cfg(argv[2], &live, &inst, !strcmp(argv[3], "install"), argc > 4, out, sizeof out)) return 1;
    fputs(out, stdout);
    return 0;
}
