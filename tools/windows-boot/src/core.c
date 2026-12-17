#include "core.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const uint32_t K[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
};

#define ROR(x, n) (((x) >> (n)) | ((x) << (32 - (n))))

static void sha_block(mb_sha256 *c, const uint8_t *p)
{
    uint32_t w[64], a, b, d, e, f, g, h, cc, t1, t2;
    int i;
    for (i = 0; i < 16; i++)
        w[i] = ((uint32_t)p[i * 4] << 24) | ((uint32_t)p[i * 4 + 1] << 16) | ((uint32_t)p[i * 4 + 2] << 8) | p[i * 4 + 3];
    for (i = 16; i < 64; i++) {
        uint32_t s0 = ROR(w[i - 15], 7) ^ ROR(w[i - 15], 18) ^ (w[i - 15] >> 3);
        uint32_t s1 = ROR(w[i - 2], 17) ^ ROR(w[i - 2], 19) ^ (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    a = c->s[0]; b = c->s[1]; cc = c->s[2]; d = c->s[3];
    e = c->s[4]; f = c->s[5]; g = c->s[6]; h = c->s[7];
    for (i = 0; i < 64; i++) {
        t1 = h + (ROR(e, 6) ^ ROR(e, 11) ^ ROR(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i];
        t2 = (ROR(a, 2) ^ ROR(a, 13) ^ ROR(a, 22)) + ((a & b) ^ (a & cc) ^ (b & cc));
        h = g; g = f; f = e; e = d + t1; d = cc; cc = b; b = a; a = t1 + t2;
    }
    c->s[0] += a; c->s[1] += b; c->s[2] += cc; c->s[3] += d;
    c->s[4] += e; c->s[5] += f; c->s[6] += g; c->s[7] += h;
}

void mb_sha256_init(mb_sha256 *c)
{
    static const uint32_t iv[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    memcpy(c->s, iv, sizeof iv);
    c->n = 0;
    c->bl = 0;
}

void mb_sha256_update(mb_sha256 *c, const void *data, size_t len)
{
    const uint8_t *p = (const uint8_t *)data;
    c->n += len;
    if (c->bl) {
        size_t take = 64 - c->bl;
        if (take > len) take = len;
        memcpy(c->b + c->bl, p, take);
        c->bl += take; p += take; len -= take;
        if (c->bl == 64) { sha_block(c, c->b); c->bl = 0; }
    }
    while (len >= 64) { sha_block(c, p); p += 64; len -= 64; }
    if (len) { memcpy(c->b, p, len); c->bl = len; }
}

void mb_sha256_final(mb_sha256 *c, uint8_t out[32])
{
    uint64_t bits = c->n * 8;
    uint8_t blk[64];
    int i;
    size_t bl = c->bl;
    memset(blk, 0, sizeof blk);
    memcpy(blk, c->b, bl);
    blk[bl] = 0x80;
    if (bl >= 56) { sha_block(c, blk); memset(blk, 0, sizeof blk); }
    for (i = 0; i < 8; i++) blk[56 + i] = (uint8_t)(bits >> (56 - 8 * i));
    sha_block(c, blk);
    for (i = 0; i < 8; i++) {
        out[i * 4] = (uint8_t)(c->s[i] >> 24);
        out[i * 4 + 1] = (uint8_t)(c->s[i] >> 16);
        out[i * 4 + 2] = (uint8_t)(c->s[i] >> 8);
        out[i * 4 + 3] = (uint8_t)c->s[i];
    }
}

void mb_hex(const uint8_t d[32], char out[65])
{
    static const char hx[] = "0123456789abcdef";
    int i;
    for (i = 0; i < 32; i++) { out[i * 2] = hx[d[i] >> 4]; out[i * 2 + 1] = hx[d[i] & 15]; }
    out[64] = 0;
}

static int lc(int c) { return (c >= 'A' && c <= 'Z') ? c + 32 : c; }
static int ishex(int c) { c = lc(c); return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'); }
static int isws(int c) { return c == ' ' || c == '\t' || c == '\r'; }

static int ci_ncmp(const char *a, const char *b, size_t n)
{
    size_t i;
    for (i = 0; i < n; i++) {
        int x = lc((unsigned char)a[i]), y = lc((unsigned char)b[i]);
        if (x != y) return x - y;
        if (!x) return 0;
    }
    return 0;
}

static const char *ci_strstr(const char *h, const char *n)
{
    size_t nl = strlen(n);
    for (; *h; h++) if (!ci_ncmp(h, n, nl)) return h;
    return NULL;
}

int mb_sums_lookup(const char *sums, const char *name, char out[65])
{
    const char *p = sums;
    size_t nl;
    if (!sums || !name) return 0;
    nl = strlen(name);
    while (*p) {
        const char *eol = strchr(p, '\n');
        const char *end = eol ? eol : p + strlen(p);
        const char *q = p;
        int i, ok = 1;
        while (q < end && isws((unsigned char)*q)) q++;
        for (i = 0; i < 64; i++) if (q + i >= end || !ishex((unsigned char)q[i])) { ok = 0; break; }
        if (ok && q + 64 < end && isws((unsigned char)q[64])) {
            const char *s = q + 64, *e = end;
            while (s < e && isws((unsigned char)*s)) s++;
            if (s < e && *s == '*') s++;
            if (e - s >= 2 && s[0] == '.' && s[1] == '/') s += 2;
            while (e > s && isws((unsigned char)e[-1])) e--;
            if ((size_t)(e - s) == nl && !memcmp(s, name, nl)) {
                for (i = 0; i < 64; i++) out[i] = (char)lc((unsigned char)q[i]);
                out[64] = 0;
                return 1;
            }
        }
        if (!eol) break;
        p = eol + 1;
    }
    return 0;
}

static const char PFX[] = "matryoshka-os-";
static const char SFX_ISO[] = "-amd64.iso";
static const char SFX_PART[] = "-amd64.iso.part";

static int verchar(int c) { return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '.' || c == '~' || c == '+' || c == '_'; }

static int take_ver(const char *s, const char *sfx, char *ver, size_t vlen, const char **rest)
{
    const char *p, *v;
    size_t sl = strlen(sfx), n;
    if (ci_ncmp(s, PFX, sizeof PFX - 1)) return 0;
    v = s + sizeof PFX - 1;
    for (p = v; *p; p++) {
        if (!ci_ncmp(p, sfx, sl)) break;
        if (!verchar((unsigned char)*p)) return 0;
    }
    if (!*p) return 0;
    n = (size_t)(p - v);
    if (!n || n >= vlen) return 0;
    memcpy(ver, v, n);
    ver[n] = 0;
    *rest = p + sl;
    return 1;
}

int mb_parse_part_name(const char *fname, char *ver, size_t vlen, int *index)
{
    const char *r;
    int v = 0, digits = 0;
    if (!take_ver(fname, SFX_PART, ver, vlen, &r)) return 0;
    for (; *r; r++) {
        if (*r < '0' || *r > '9' || digits > 6) return 0;
        v = v * 10 + (*r - '0');
        digits++;
    }
    if (!digits) return 0;
    *index = v;
    return 1;
}

int mb_parse_iso_name(const char *fname, char *ver, size_t vlen)
{
    const char *r;
    if (!take_ver(fname, SFX_ISO, ver, vlen, &r)) return 0;
    return *r == 0;
}

int mb_vercmp(const char *a, const char *b)
{
    while (*a || *b) {
        if (*a >= '0' && *a <= '9' && *b >= '0' && *b <= '9') {
            char *ea, *eb;
            unsigned long x = strtoul(a, &ea, 10), y = strtoul(b, &eb, 10);
            if (x != y) return x < y ? -1 : 1;
            a = ea;
            b = eb;
        } else {
            int x = lc((unsigned char)*a), y = lc((unsigned char)*b);
            if (x != y) return x < y ? -1 : 1;
            if (*a) a++;
            if (*b) b++;
        }
    }
    return 0;
}

int mb_iso_name(const char *ver, char *out, size_t n)
{
    int r = snprintf(out, n, "%s%s%s", PFX, ver, SFX_ISO);
    return r > 0 && (size_t)r < n;
}

int mb_part_name(const char *ver, int index, char *out, size_t n)
{
    int r = snprintf(out, n, "%s%s%s%02d", PFX, ver, SFX_PART, index);
    return r > 0 && (size_t)r < n;
}

static uint32_t le32(const uint8_t *p) { return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24); }

static int iso_plain_eq(const uint8_t *n, int len, const char *want, size_t wl)
{
    int i;
    for (i = 0; i < len; i++) if (n[i] == ';') { len = i; break; }
    while (len > 0 && n[len - 1] == '.') len--;
    if ((size_t)len != wl) return 0;
    for (i = 0; i < len; i++) if (lc(n[i]) != lc((unsigned char)want[i])) return 0;
    return 1;
}

static int iso_rr_eq(const uint8_t *rec, int rl, const char *want, size_t wl)
{
    int nl = rec[32];
    int p = 33 + nl + ((nl & 1) ? 0 : 1);
    char name[256];
    size_t got = 0;
    int found = 0;
    while (p + 4 <= rl) {
        int el = rec[p + 2];
        if (el < 4 || p + el > rl) break;
        if (rec[p] == 'N' && rec[p + 1] == 'M' && el >= 5) {
            int k = el - 5;
            if (got + (size_t)k < sizeof name) { memcpy(name + got, rec + p + 5, (size_t)k); got += (size_t)k; found = 1; }
        }
        p += el;
    }
    return found && got == wl && !ci_ncmp(name, want, wl);
}

int mb_iso_find(mb_read_at rd, void *ctx, const char *path, uint64_t *off, uint64_t *size)
{
    uint8_t pvd[2048];
    uint32_t lba, len;
    int isdir = 1;
    const char *p = path;
    if (rd(ctx, 16 * 2048ULL, pvd, sizeof pvd)) return 0;
    if (pvd[0] != 1 || memcmp(pvd + 1, "CD001", 5)) return 0;
    lba = le32(pvd + 156 + 2);
    len = le32(pvd + 156 + 10);
    while (*p == '/') p++;
    while (*p) {
        const char *e = strchr(p, '/');
        size_t wl = e ? (size_t)(e - p) : strlen(p);
        uint8_t *buf;
        uint32_t pos = 0;
        int hit = 0;
        if (!isdir || len == 0 || len > (8u << 20)) return 0;
        buf = (uint8_t *)malloc(len);
        if (!buf) return 0;
        if (rd(ctx, (uint64_t)lba * 2048ULL, buf, len)) { free(buf); return 0; }
        while (pos < len) {
            int rl = buf[pos];
            if (rl == 0) { pos = (pos / 2048 + 1) * 2048; continue; }
            if (rl < 34 || pos + (uint32_t)rl > len) break;
            {
                const uint8_t *r = buf + pos;
                int nl = r[32];
                if (!(nl == 1 && (r[33] == 0 || r[33] == 1)) && 33 + nl <= rl) {
                    if (iso_rr_eq(r, rl, p, wl) || iso_plain_eq(r + 33, nl, p, wl)) {
                        lba = le32(r + 2);
                        len = le32(r + 10);
                        isdir = (r[25] & 2) != 0;
                        hit = 1;
                        break;
                    }
                }
            }
            pos += (uint32_t)rl;
        }
        free(buf);
        if (!hit) return 0;
        p += wl;
        while (*p == '/') p++;
    }
    if (isdir) return 0;
    *off = (uint64_t)lba * 2048ULL;
    *size = len;
    return 1;
}

static const char *skip_ws(const char *s) { while (*s == ' ' || *s == '\t') s++; return s; }

static int starts_word(const char *s, const char *w)
{
    size_t n = strlen(w);
    return !strncmp(s, w, n) && (s[n] == ' ' || s[n] == '\t');
}

static void copy_trim(char *dst, size_t dl, const char *s, const char *e)
{
    size_t n;
    while (s < e && (*s == ' ' || *s == '\t')) s++;
    while (e > s && (e[-1] == ' ' || e[-1] == '\t' || e[-1] == '\r')) e--;
    n = (size_t)(e - s);
    if (n >= dl) n = dl - 1;
    memcpy(dst, s, n);
    dst[n] = 0;
}

int mb_cfg_extract(const char *cfg, mb_entry *live, mb_entry *inst)
{
    const char *p = cfg;
    int in = 0, have_live = 0, have_inst = 0;
    mb_entry cur;
    memset(live, 0, sizeof *live);
    memset(inst, 0, sizeof *inst);
    memset(&cur, 0, sizeof cur);
    while (p && *p) {
        const char *eol = strchr(p, '\n');
        const char *end = eol ? eol : p + strlen(p);
        const char *s = skip_ws(p);
        if (starts_word(s, "menuentry")) {
            in = 1;
            memset(&cur, 0, sizeof cur);
        } else if (starts_word(s, "submenu")) {
            in = 0;
        } else if (in && starts_word(s, "linux")) {
            const char *a = skip_ws(s + 5), *b = a;
            while (b < end && *b != ' ' && *b != '\t') b++;
            copy_trim(cur.linux_path, sizeof cur.linux_path, a, b);
            copy_trim(cur.args, sizeof cur.args, b, end);
        } else if (in && starts_word(s, "initrd")) {
            const char *a = skip_ws(s + 6), *b = a;
            while (b < end && *b != ' ' && *b != '\t' && *b != '\r') b++;
            copy_trim(cur.initrd_path, sizeof cur.initrd_path, a, b);
        } else if (in && *s == '}') {
            in = 0;
            if (cur.linux_path[0] == '/' && cur.initrd_path[0] == '/' && strstr(cur.args, "boot=live")) {
                int is_inst = strstr(cur.args, "matryoshka.install") != NULL;
                if (!have_live && !is_inst && strstr(cur.args, "findiso=")) { *live = cur; have_live = 1; }
                if (!have_inst && is_inst) { *inst = cur; have_inst = 1; }
            }
        }
        if (!eol) break;
        p = eol + 1;
    }
    return (have_live ? 1 : 0) | (have_inst ? 2 : 0);
}

static int has_token(const char *args, const char *tok)
{
    size_t n = strlen(tok);
    const char *p = args;
    while ((p = strstr(p, tok)) != NULL) {
        int left = (p == args) || p[-1] == ' ' || p[-1] == '\t';
        int right = p[n] == 0 || p[n] == ' ' || p[n] == '\t';
        if (left && right) return 1;
        p += n;
    }
    return 0;
}

static int append(char *buf, size_t bl, const char *s)
{
    size_t a = strlen(buf), b = strlen(s);
    if (a + b + 1 >= bl) return 0;
    buf[a] = ' ';
    memcpy(buf + a + 1, s, b + 1);
    return 1;
}

int mb_entry_finish(mb_entry *e, const char *iso_rel, int install)
{
    char out[1024];
    const char *p = e->args;
    size_t o = 0, il = strlen(iso_rel);
    char tmp[600];
    if (strchr(iso_rel, ' ') || strchr(iso_rel, '"') || strchr(iso_rel, '$') || iso_rel[0] != '/') return 0;
    while (*p) {
        size_t sk = 0;
        if (!strncmp(p, "${iso_path}", 11)) sk = 11;
        else if (!strncmp(p, "$iso_path", 9)) sk = 9;
        if (sk) {
            if (o + il >= sizeof out) return 0;
            memcpy(out + o, iso_rel, il);
            o += il;
            p += sk;
        } else {
            if (o + 1 >= sizeof out) return 0;
            out[o++] = *p++;
        }
    }
    out[o] = 0;
    if (strchr(out, '$')) return 0;
    if (!strstr(out, "findiso=")) {
        snprintf(tmp, sizeof tmp, "findiso=%s", iso_rel);
        if (!append(out, sizeof out, tmp)) return 0;
    }
    if (install) {
        if (!has_token(out, "toram") && !append(out, sizeof out, "toram")) return 0;
        if (!has_token(out, "matryoshka.install=1") && !append(out, sizeof out, "matryoshka.install=1")) return 0;
    }
    memcpy(e->args, out, strlen(out) + 1);
    return 1;
}

int mb_grub_cfg(const char *iso_rel, const mb_entry *live, const mb_entry *inst, int install_default, int esp_kernel, char *out, size_t n)
{
    char head[1400], kl[300], ki[300], kl2[300], ki2[300];
    int r;
    if (esp_kernel) {
        snprintf(head, sizeof head,
            "set timeout=5\n"
            "set default=%d\n"
            "set matryoshka_esp=$root\n"
            "if [ x$feature_default_font_path = xy ] ; then\n"
            "\tif loadfont unicode ; then\n"
            "\t\tset gfxmode=auto\n"
            "\t\tinsmod all_video\n"
            "\t\tinsmod gfxterm\n"
            "\t\tterminal_output gfxterm\n"
            "\tfi\n"
            "fi\n",
            install_default ? 1 : 0);
        snprintf(kl, sizeof kl, "($matryoshka_esp)/EFI/Matryoshka/vmlinuz");
        snprintf(ki, sizeof ki, "($matryoshka_esp)/EFI/Matryoshka/initrd.img");
        memcpy(kl2, kl, sizeof kl);
        memcpy(ki2, ki, sizeof ki);
    } else {
        snprintf(head, sizeof head,
            "set timeout=5\n"
            "set default=%d\n"
            "set matryoshka_iso=\"%s\"\n"
            "search --no-floppy --file --set=root \"$matryoshka_iso\"\n"
            "if [ ! -f \"($root)$matryoshka_iso\" ] ; then\n"
            "\techo \"Matryoshka: ISO not found: $matryoshka_iso\"\n"
            "\techo \"Going back in 15 seconds.\"\n"
            "\tsleep 15\n"
            "\tif [ \"$grub_platform\" = efi ] ; then exit ; else reboot ; fi\n"
            "fi\n"
            "loopback loop \"($root)$matryoshka_iso\"\n"
            "set iso_path=\"$matryoshka_iso\"\n"
            "export iso_path\n"
            "if loadfont (loop)/boot/grub/unicode.pf2 ; then\n"
            "\tset gfxmode=auto\n"
            "\tinsmod all_video\n"
            "\tinsmod gfxterm\n"
            "\tterminal_output gfxterm\n"
            "fi\n",
            install_default ? 1 : 0, iso_rel);
        snprintf(kl, sizeof kl, "(loop)%s", live->linux_path);
        snprintf(ki, sizeof ki, "(loop)%s", live->initrd_path);
        snprintf(kl2, sizeof kl2, "(loop)%s", inst->linux_path);
        snprintf(ki2, sizeof ki2, "(loop)%s", inst->initrd_path);
    }
    r = snprintf(out, n,
        "%s"
        "menuentry \"Матрёшка: живая система (Live)\" {\n"
        "\tlinux %s %s\n"
        "\tinitrd %s\n"
        "}\n"
        "menuentry \"Матрёшка: установка (Install)\" {\n"
        "\tlinux %s %s\n"
        "\tinitrd %s\n"
        "}\n"
        "%s"
        "menuentry \"Вернуться в Windows (Back to Windows)\" {\n"
        "\tif [ \"$grub_platform\" = efi ] ; then exit ; else reboot ; fi\n"
        "}\n",
        head, kl, live->args, ki, kl2, inst->args, ki2,
        esp_kernel ? "" :
        "menuentry \"Полное меню Матрёшки (Full menu)\" {\n"
        "\tset root=(loop)\n"
        "\tset prefix=(loop)/boot/grub\n"
        "\tconfigfile /boot/grub/loopback.cfg\n"
        "}\n");
    return r > 0 && (size_t)r < n;
}

static int guid_at(const char *p, char guid[40])
{
    int i;
    if (p[0] != '{') return 0;
    for (i = 1; i <= 36; i++) {
        int c = (unsigned char)p[i];
        if (i == 9 || i == 14 || i == 19 || i == 24) { if (c != '-') return 0; }
        else if (!ishex(c)) return 0;
    }
    if (p[37] != '}') return 0;
    memcpy(guid, p, 38);
    guid[38] = 0;
    return 1;
}

int mb_bcd_parse_copy(const char *out, char guid[40])
{
    const char *p;
    for (p = out; *p; p++) if (guid_at(p, guid)) return 1;
    return 0;
}

int mb_bcd_find_entries(const char *enum_out, const char *needle, char guids[][40], int max)
{
    const char *p = enum_out;
    int count = 0;
    while (*p && count < max) {
        const char *q = p, *be = NULL;
        int seen = 0;
        while (*q) {
            const char *eol = strchr(q, '\n');
            const char *t;
            int blank = 1;
            if (!eol) eol = q + strlen(q);
            for (t = q; t < eol; t++) if (!isws((unsigned char)*t)) { blank = 0; break; }
            if (blank && seen) { be = q; q = *eol ? eol + 1 : eol; break; }
            if (!blank) seen = 1;
            q = *eol ? eol + 1 : eol;
        }
        if (!be) be = q;
        {
            size_t len = (size_t)(be - p);
            char *blk = (char *)malloc(len + 1);
            if (!blk) return count;
            memcpy(blk, p, len);
            blk[len] = 0;
            if (ci_strstr(blk, needle)) {
                const char *s;
                for (s = blk; *s; s++) {
                    char g[40];
                    if (guid_at(s, g)) {
                        int i, dup = 0;
                        for (i = 0; i < count; i++) if (!ci_ncmp(guids[i], g, 38)) dup = 1;
                        if (!dup) memcpy(guids[count++], g, 39);
                        break;
                    }
                }
            }
            free(blk);
        }
        if (q == p) break;
        p = q;
    }
    return count;
}

int mb_parse_bitlocker(const char *out, char letter, int *conversion, int *protection)
{
    const char *p = out;
    while (p && *p) {
        const char *s = p;
        while (isws((unsigned char)*s)) s++;
        if (lc((unsigned char)s[0]) == lc((unsigned char)letter) && s[1] == ':' && s[2] == '|') {
            char *e;
            long c = strtol(s + 3, &e, 10);
            if (*e == '|') {
                long pr = strtol(e + 1, NULL, 10);
                *conversion = (int)c;
                *protection = (int)pr;
                return 1;
            }
        }
        p = strchr(p, '\n');
        if (p) p++;
    }
    return 0;
}

void mb_join(mb_join_io *io, int nparts, const char *const *part_names, const char *sums, const char *iso_name, uint8_t *buf, size_t buflen, mb_join_result *res)
{
    mb_sha256 all;
    uint8_t d[32];
    char want_iso[65];
    int have_iso, i;
    uint64_t done = 0;
    memset(res, 0, sizeof *res);
    res->bad_part = -1;
    have_iso = sums && iso_name && mb_sums_lookup(sums, iso_name, want_iso);
    mb_sha256_init(&all);
    for (i = 0; i < nparts; i++) {
        mb_sha256 ps;
        char want[65], got[65];
        int hp = sums && mb_sums_lookup(sums, part_names[i], want);
        mb_sha256_init(&ps);
        for (;;) {
            int64_t n;
            if (io->cancelled && io->cancelled(io->ctx)) { res->code = MBJ_CANCELLED; return; }
            n = io->read(io->ctx, i, buf, buflen);
            if (n < 0) { res->code = MBJ_ERR_READ; res->bad_part = i; return; }
            if (n == 0) break;
            mb_sha256_update(&all, buf, (size_t)n);
            mb_sha256_update(&ps, buf, (size_t)n);
            if (io->write && io->write(io->ctx, buf, (size_t)n)) { res->code = MBJ_ERR_WRITE; return; }
            done += (uint64_t)n;
            if (io->progress) io->progress(io->ctx, done);
        }
        mb_sha256_final(&ps, d);
        mb_hex(d, got);
        if (hp) {
            if (strcmp(got, want)) { res->code = MBJ_ERR_PART_SUM; res->bad_part = i; return; }
            res->parts_checked++;
        }
    }
    mb_sha256_final(&all, d);
    mb_hex(d, res->iso_sha);
    if (have_iso) {
        if (strcmp(res->iso_sha, want_iso)) { res->code = MBJ_ERR_ISO_SUM; return; }
        res->iso_checked = 1;
    }
    res->code = (res->iso_checked || (nparts > 0 && res->parts_checked == nparts)) ? MBJ_OK : MBJ_UNVERIFIED;
}
