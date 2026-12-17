#ifndef MB_CORE_H
#define MB_CORE_H

#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint32_t s[8];
    uint64_t n;
    uint8_t b[64];
    size_t bl;
} mb_sha256;

void mb_sha256_init(mb_sha256 *c);
void mb_sha256_update(mb_sha256 *c, const void *data, size_t len);
void mb_sha256_final(mb_sha256 *c, uint8_t out[32]);
void mb_hex(const uint8_t d[32], char out[65]);

int mb_sums_lookup(const char *sums, const char *name, char out[65]);
int mb_parse_part_name(const char *fname, char *ver, size_t vlen, int *index);
int mb_parse_iso_name(const char *fname, char *ver, size_t vlen);
int mb_vercmp(const char *a, const char *b);
int mb_iso_name(const char *ver, char *out, size_t n);
int mb_part_name(const char *ver, int index, char *out, size_t n);

typedef int (*mb_read_at)(void *ctx, uint64_t off, void *buf, size_t len);
int mb_iso_find(mb_read_at rd, void *ctx, const char *path, uint64_t *off, uint64_t *size);

typedef struct {
    char linux_path[160];
    char args[1024];
    char initrd_path[160];
} mb_entry;

int mb_cfg_extract(const char *cfg, mb_entry *live, mb_entry *inst);
int mb_entry_finish(mb_entry *e, const char *iso_rel, int install);
int mb_grub_cfg(const char *iso_rel, const mb_entry *live, const mb_entry *inst, int install_default, int esp_kernel, char *out, size_t n);

int mb_bcd_parse_copy(const char *out, char guid[40]);
int mb_bcd_find_entries(const char *enum_out, const char *needle, char guids[][40], int max);
int mb_parse_bitlocker(const char *out, char letter, int *conversion, int *protection);

enum {
    MBJ_OK = 0,
    MBJ_UNVERIFIED = 1,
    MBJ_ERR_READ = -1,
    MBJ_ERR_WRITE = -2,
    MBJ_ERR_PART_SUM = -3,
    MBJ_ERR_ISO_SUM = -4,
    MBJ_CANCELLED = -5
};

typedef struct {
    void *ctx;
    int64_t (*read)(void *ctx, int part, void *buf, size_t len);
    int (*write)(void *ctx, const void *buf, size_t len);
    void (*progress)(void *ctx, uint64_t done);
    int (*cancelled)(void *ctx);
} mb_join_io;

typedef struct {
    int code;
    int bad_part;
    int parts_checked;
    int iso_checked;
    char iso_sha[65];
} mb_join_result;

void mb_join(mb_join_io *io, int nparts, const char *const *part_names, const char *sums, const char *iso_name, uint8_t *buf, size_t buflen, mb_join_result *res);

#endif
