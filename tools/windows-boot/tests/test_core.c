#include "../src/core.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int fails = 0, checks = 0;
#define CHECK(c) do { checks++; if (!(c)) { fails++; printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); } } while (0)

static char *slurp(const char *path, size_t *len)
{
    FILE *f = fopen(path, "rb");
    char *b;
    long n;
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    n = ftell(f);
    fseek(f, 0, SEEK_SET);
    b = (char *)malloc((size_t)n + 1);
    if (fread(b, 1, (size_t)n, f) != (size_t)n) { fclose(f); free(b); return NULL; }
    b[n] = 0;
    fclose(f);
    if (len) *len = (size_t)n;
    return b;
}

static void hash_str(const char *s, char out[65])
{
    mb_sha256 c;
    uint8_t d[32];
    mb_sha256_init(&c);
    mb_sha256_update(&c, s, strlen(s));
    mb_sha256_final(&c, d);
    mb_hex(d, out);
}

static void test_sha(void)
{
    char h[65];
    char big[1001];
    mb_sha256 c;
    uint8_t d[32];
    int i;
    hash_str("", h);
    CHECK(!strcmp(h, "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"));
    hash_str("abc", h);
    CHECK(!strcmp(h, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"));
    hash_str("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq", h);
    CHECK(!strcmp(h, "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"));
    memset(big, 'a', 1000);
    big[1000] = 0;
    mb_sha256_init(&c);
    for (i = 0; i < 1000; i++) mb_sha256_update(&c, big, 1000);
    mb_sha256_final(&c, d);
    mb_hex(d, h);
    CHECK(!strcmp(h, "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0"));
}

static void test_names(void)
{
    char v[64], n[128];
    int idx = -1;
    CHECK(mb_parse_part_name("matryoshka-os-18.7.2-amd64.iso.part01", v, sizeof v, &idx));
    CHECK(!strcmp(v, "18.7.2") && idx == 1);
    CHECK(mb_parse_part_name("Matryoshka-OS-18.10.0-AMD64.ISO.PART12", v, sizeof v, &idx) && idx == 12);
    CHECK(!mb_parse_part_name("matryoshka-os-18.7.2-amd64.iso", v, sizeof v, &idx));
    CHECK(!mb_parse_part_name("matryoshka-os-18.7.2-amd64.iso.part", v, sizeof v, &idx));
    CHECK(!mb_parse_part_name("matryoshka-os-18 7-amd64.iso.part00", v, sizeof v, &idx));
    CHECK(!mb_parse_part_name("matryoshka-os-18.7.2-amd64.iso.part00 (1)", v, sizeof v, &idx));
    CHECK(mb_parse_iso_name("matryoshka-os-18.7.1-amd64.iso", v, sizeof v) && !strcmp(v, "18.7.1"));
    CHECK(!mb_parse_iso_name("matryoshka-os-18.7.1-amd64.iso.part00", v, sizeof v));
    CHECK(mb_vercmp("18.7.2", "18.7.10") < 0);
    CHECK(mb_vercmp("18.10.0", "18.9.9") > 0);
    CHECK(mb_vercmp("18.7.1", "18.7.1") == 0);
    CHECK(mb_iso_name("18.7.2", n, sizeof n) && !strcmp(n, "matryoshka-os-18.7.2-amd64.iso"));
    CHECK(mb_part_name("18.7.2", 1, n, sizeof n) && !strcmp(n, "matryoshka-os-18.7.2-amd64.iso.part01"));
}

static void test_sums(void)
{
    const char *s =
        "4767b2803f8cc739b2feeeeb65e0a9f17e0814eeb82a9c6f990c3af347dbf149  matryoshka-os-1-amd64.iso\r\n"
        "B2833D6CCDEFFA7A38EBDE32A58F8AA5D0B94001B7E3EC5FB08C3B18589792F5 *matryoshka-os-1-amd64.iso.part00\n"
        "0d6ef9e79a7c9debd1bb8717fe039de6f53fc7a0ea7a4acd3cef579f48f9c550  ./matryoshka-os-1-amd64.iso.part01";
    char h[65];
    CHECK(mb_sums_lookup(s, "matryoshka-os-1-amd64.iso", h) && !strcmp(h, "4767b2803f8cc739b2feeeeb65e0a9f17e0814eeb82a9c6f990c3af347dbf149"));
    CHECK(mb_sums_lookup(s, "matryoshka-os-1-amd64.iso.part00", h) && !strcmp(h, "b2833d6ccdeffa7a38ebde32a58f8aa5d0b94001b7e3ec5fb08c3b18589792f5"));
    CHECK(mb_sums_lookup(s, "matryoshka-os-1-amd64.iso.part01", h));
    CHECK(!mb_sums_lookup(s, "matryoshka-os-1-amd64.iso.part02", h));
    CHECK(!mb_sums_lookup(s, "matryoshka-os-1-amd64", h));
}

typedef struct { FILE *in[8]; FILE *out; int corrupt_part; long corrupt_at; long pos[8]; } jctx;

static int64_t jread(void *c, int part, void *buf, size_t len)
{
    jctx *j = (jctx *)c;
    size_t n = fread(buf, 1, len, j->in[part]);
    if (ferror(j->in[part])) return -1;
    if (part == j->corrupt_part && j->corrupt_at >= j->pos[part] && j->corrupt_at < j->pos[part] + (long)n)
        ((uint8_t *)buf)[j->corrupt_at - j->pos[part]] ^= 0x55;
    j->pos[part] += (long)n;
    return (int64_t)n;
}

static int jwrite(void *c, const void *buf, size_t len)
{
    jctx *j = (jctx *)c;
    return fwrite(buf, 1, len, j->out) == len ? 0 : 1;
}

static int run_join(const char *dir, const char *ver, int nparts, const char *sums, int corrupt_part, mb_join_result *res)
{
    jctx j;
    mb_join_io io;
    char names[8][128], path[2048], iso[128];
    const char *pn[8];
    uint8_t *buf = (uint8_t *)malloc(65536);
    int i;
    memset(&j, 0, sizeof j);
    j.corrupt_part = corrupt_part;
    j.corrupt_at = 12345;
    for (i = 0; i < nparts; i++) {
        mb_part_name(ver, i, names[i], sizeof names[i]);
        pn[i] = names[i];
        snprintf(path, sizeof path, "%s/%s", dir, names[i]);
        j.in[i] = fopen(path, "rb");
        if (!j.in[i]) return 0;
    }
    mb_iso_name(ver, iso, sizeof iso);
    snprintf(path, sizeof path, "%s/joined.iso", dir);
    j.out = fopen(path, "wb");
    memset(&io, 0, sizeof io);
    io.ctx = &j;
    io.read = jread;
    io.write = jwrite;
    mb_join(&io, nparts, pn, sums, iso, buf, 65536, res);
    for (i = 0; i < nparts; i++) fclose(j.in[i]);
    fclose(j.out);
    free(buf);
    return 1;
}

static void test_join(const char *dir)
{
    char path[512];
    char *sums, *a, *b;
    size_t la, lb;
    mb_join_result res;
    snprintf(path, sizeof path, "%s/SHA256SUMS", dir);
    sums = slurp(path, NULL);
    CHECK(sums != NULL);
    if (!sums) return;
    CHECK(run_join(dir, "9.9.9", 3, sums, -1, &res));
    CHECK(res.code == MBJ_OK && res.iso_checked == 1 && res.parts_checked == 3);
    snprintf(path, sizeof path, "%s/joined.iso", dir);
    a = slurp(path, &la);
    snprintf(path, sizeof path, "%s/matryoshka-os-9.9.9-amd64.iso", dir);
    b = slurp(path, &lb);
    CHECK(a && b && la == lb && !memcmp(a, b, la));
    free(a);
    free(b);
    CHECK(run_join(dir, "9.9.9", 3, sums, 1, &res));
    CHECK(res.code == MBJ_ERR_PART_SUM && res.bad_part == 1);
    CHECK(run_join(dir, "9.9.9", 3, NULL, -1, &res));
    CHECK(res.code == MBJ_UNVERIFIED);
    CHECK(run_join(dir, "9.9.9", 2, sums, -1, &res));
    CHECK(res.code == MBJ_ERR_ISO_SUM);
    {
        const char *only_iso = "0000000000000000000000000000000000000000000000000000000000000000  matryoshka-os-9.9.9-amd64.iso\n";
        CHECK(run_join(dir, "9.9.9", 3, only_iso, -1, &res));
        CHECK(res.code == MBJ_ERR_ISO_SUM && res.bad_part == -1);
    }
    free(sums);
}

typedef struct { FILE *f; } isoctx;

static int iso_rd(void *c, uint64_t off, void *buf, size_t len)
{
    isoctx *x = (isoctx *)c;
    if (fseeko(x->f, (off_t)off, SEEK_SET)) return 1;
    return fread(buf, 1, len, x->f) == len ? 0 : 1;
}

static int iso_get(const char *iso, const char *p, char **data, size_t *len)
{
    isoctx x;
    uint64_t off, sz;
    int ok;
    x.f = fopen(iso, "rb");
    if (!x.f) return 0;
    ok = mb_iso_find(iso_rd, &x, p, &off, &sz);
    if (ok && data) {
        *data = (char *)malloc(sz + 1);
        ok = !iso_rd(&x, off, *data, sz);
        (*data)[sz] = 0;
        *len = sz;
    }
    fclose(x.f);
    return ok;
}

static void test_cfg(const char *cfg, const char *tag)
{
    mb_entry live, inst;
    char out[8192];
    int m = mb_cfg_extract(cfg, &live, &inst);
    printf("[%s] cfg extract mask=%d live=%s initrd=%s\n", tag, m, live.linux_path, live.initrd_path);
    CHECK(m == 3);
    CHECK(strstr(live.args, "boot=live") && !strstr(live.args, "matryoshka.install"));
    CHECK(strstr(inst.args, "matryoshka.install") != NULL);
    inst = live;
    CHECK(mb_entry_finish(&live, "/Matryoshka/matryoshka-os-1-amd64.iso", 0));
    CHECK(mb_entry_finish(&inst, "/Matryoshka/matryoshka-os-1-amd64.iso", 1));
    CHECK(strstr(inst.args, " toram matryoshka.install=1") != NULL);
    CHECK(!strstr(inst.args, "matryoshka.install "));
    CHECK(strstr(live.args, "findiso=/Matryoshka/matryoshka-os-1-amd64.iso") != NULL);
    CHECK(!strchr(live.args, '$') && !strchr(inst.args, '$'));
    CHECK(strstr(inst.args, " toram") && strstr(inst.args, "matryoshka.install=1"));
    CHECK(!strstr(live.args, "toram"));
    CHECK(mb_grub_cfg("/Matryoshka/matryoshka-os-1-amd64.iso", &live, &inst, 1, 0, out, sizeof out));
    CHECK(strstr(out, "set default=1") != NULL && strstr(out, "loopback loop") && strstr(out, "linux (loop)/live/vmlinuz"));
    CHECK(mb_grub_cfg("/Matryoshka/matryoshka-os-1-amd64.iso", &live, &inst, 1, 1, out, sizeof out));
    CHECK(strstr(out, "($matryoshka_esp)/EFI/Matryoshka/vmlinuz") && !strstr(out, "loopback") && strstr(out, "findiso=/Matryoshka/"));
    CHECK(mb_grub_cfg("/Matryoshka/matryoshka-os-1-amd64.iso", &live, &inst, 0, 0, out, sizeof out));
    CHECK(strstr(out, "set default=0") != NULL);
    CHECK(!mb_entry_finish(&live, "/Has Space/x.iso", 0));
}

static void test_iso(const char *iso)
{
    char *d = NULL, *cfg = NULL;
    size_t l = 0, lc = 0;
    CHECK(iso_get(iso, "/EFI/boot/bootx64.efi", &d, &l));
    CHECK(d && l > 1000 && d[0] == 'M' && d[1] == 'Z');
    free(d);
    d = NULL;
    CHECK(iso_get(iso, "/EFI/BOOT/GRUBX64.EFI", &d, &l));
    CHECK(d && d[0] == 'M' && d[1] == 'Z');
    free(d);
    CHECK(iso_get(iso, "/boot/grub/grub.cfg", &cfg, &lc));
    CHECK(!iso_get(iso, "/boot/grub/nonexistent.cfg", NULL, NULL));
    CHECK(!iso_get(iso, "/boot/grub", NULL, NULL));
    if (cfg) test_cfg(cfg, iso);
    free(cfg);
}

static void test_bcd(void)
{
    const char *copy_en = "The entry was successfully copied to {3f2a5c1e-0b7d-11ef-9a4b-806e6f6e6963}.\r\n";
    const char *copy_ru = "\x87\xa0\xaf\xa8\xe1\xec \xe3\xe1\xaf\xa5\xe8\xad\xae \xe1\xaa\xae\xaf\xa8\xe0\xae\xa2\xa0\xad\xa0 \xa2 {AB12CD34-0000-1111-2222-333344445555}.\r\n";
    const char *enum_fw =
        "Firmware Boot Manager\r\n"
        "---------------------\r\n"
        "identifier              {fwbootmgr}\r\n"
        "displayorder            {bootmgr}\r\n"
        "                        {3f2a5c1e-0b7d-11ef-9a4b-806e6f6e6963}\r\n"
        "bootsequence            {3f2a5c1e-0b7d-11ef-9a4b-806e6f6e6963}\r\n"
        "\r\n"
        "Windows Boot Manager\r\n"
        "--------------------\r\n"
        "identifier              {bootmgr}\r\n"
        "device                  partition=\\Device\\HarddiskVolume1\r\n"
        "path                    \\EFI\\Microsoft\\Boot\\bootmgfw.efi\r\n"
        "default                 {current}\r\n"
        "resumeobject            {9d1f3b1e-0000-0000-0000-000000000001}\r\n"
        "\r\n"
        "Windows Boot Manager\r\n"
        "--------------------\r\n"
        "identifier              {3f2a5c1e-0b7d-11ef-9a4b-806e6f6e6963}\r\n"
        "device                  partition=\\Device\\HarddiskVolume1\r\n"
        "path                    \\EFI\\Matryoshka\\shimx64.efi\r\n"
        "description             Matryoshka\r\n"
        "\r\n"
        "Real-mode Boot Sector\r\n"
        "---------------------\r\n"
        "identifier              {11111111-2222-3333-4444-555555555555}\r\n"
        "device                  partition=C:\r\n"
        "path                    \\matryoshka\\g2ldr.mbr\r\n"
        "description             Matryoshka\r\n";
    char g[40], gs[8][40];
    int n;
    CHECK(mb_bcd_parse_copy(copy_en, g) && !strcmp(g, "{3f2a5c1e-0b7d-11ef-9a4b-806e6f6e6963}"));
    CHECK(mb_bcd_parse_copy(copy_ru, g) && !strcmp(g, "{AB12CD34-0000-1111-2222-333344445555}"));
    CHECK(!mb_bcd_parse_copy("Error {bootmgr}", g));
    n = mb_bcd_find_entries(enum_fw, "\\Matryoshka\\", gs, 8);
    CHECK(n == 2);
    CHECK(n >= 1 && !strcmp(gs[0], "{3f2a5c1e-0b7d-11ef-9a4b-806e6f6e6963}"));
    CHECK(n >= 2 && !strcmp(gs[1], "{11111111-2222-3333-4444-555555555555}"));
    CHECK(mb_bcd_find_entries(enum_fw, "\\EFI\\Nothing\\", gs, 8) == 0);
}

static void test_bitlocker(void)
{
    int c = -1, p = -1;
    CHECK(mb_parse_bitlocker("D:|0|0\r\nC:|1|1\r\n", 'C', &c, &p) && c == 1 && p == 1);
    CHECK(mb_parse_bitlocker("C:|0|0\r\n", 'c', &c, &p) && c == 0 && p == 0);
    CHECK(!mb_parse_bitlocker("garbage\r\n", 'C', &c, &p));
    CHECK(!mb_parse_bitlocker("", 'C', &c, &p));
}

int main(int argc, char **argv)
{
    int i;
    test_sha();
    test_names();
    test_sums();
    test_bcd();
    test_bitlocker();
    if (argc > 1) test_join(argv[1]);
    for (i = 2; i < argc; i++) test_iso(argv[i]);
    printf("%d checks, %d failed\n", checks, fails);
    return fails ? 1 : 0;
}
