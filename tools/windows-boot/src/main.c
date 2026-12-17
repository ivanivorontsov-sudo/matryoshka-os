#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0602
#include <windows.h>
#include <commctrl.h>
#include <shlobj.h>
#include <knownfolders.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

#include "core.h"
#include "resource.h"

#define WM_APP_PROG (WM_APP + 1)
#define WM_APP_DONE (WM_APP + 2)
#define MAXPARTS 64

enum { ID_EDIT = 100, ID_BROWSE, ID_JOIN, ID_BOOT, ID_REMOVE, ID_DELISO, ID_LIVE, ID_INST, ID_EXIT };

static const wchar_t *T_TITLE = L"Матрёшка: загрузка из Windows";
static const wchar_t *T_WARN =
    L"ВНИМАНИЕ! ВОЗМОЖНА ПОТЕРЯ ДАННЫХ. СДЕЛАЙТЕ КОПИЮ ВАЖНЫХ ФАЙЛОВ ПЕРЕД ЗАПУСКОМ.\r\n"
    L"ПРОГРАММА НАПИСАНА ИИ И НЕ ПРОВЕРЯЛАСЬ НА НАСТОЯЩЕМ КОМПЬЮТЕРЕ С WINDOWS.\r\n"
    L"ОНА МЕНЯЕТ НАСТРОЙКИ ЗАГРУЗКИ: ДОБАВЛЯЕТ СВОЮ ЗАПИСЬ И ОДНОРАЗОВУЮ ЗАГРУЗКУ МАТРЁШКИ.";
static const wchar_t *T_BITLOCKER =
    L"ВНИМАНИЕ! НА СИСТЕМНОМ ДИСКЕ ВКЛЮЧЁН BITLOCKER (ШИФРОВАНИЕ). ПОДГОТОВЬТЕ КЛЮЧ ВОССТАНОВЛЕНИЯ ДО ПЕРЕЗАГРУЗКИ: "
    L"КОМПЬЮТЕР МОЖЕТ ЗАПРОСИТЬ ЕГО. БЕЗ КЛЮЧА МОЖНО ПОТЕРЯТЬ ДОСТУП К ДАННЫМ. ПРОГРАММА САМА BITLOCKER НЕ ТРОГАЕТ.";
static const wchar_t *T_BITLOCKER_UNKNOWN =
    L"ВНИМАНИЕ! НЕ УДАЛОСЬ ПРОВЕРИТЬ, ВКЛЮЧЁН ЛИ BITLOCKER. ЕСЛИ ДИСК ЗАШИФРОВАН, ПОДГОТОВЬТЕ КЛЮЧ ВОССТАНОВЛЕНИЯ ДО ПЕРЕЗАГРУЗКИ.";
static const wchar_t *T_SECUREBOOT =
    L"ВНИМАНИЕ! ПРИ ВКЛЮЧЁННОЙ БЕЗОПАСНОЙ ЗАГРУЗКЕ (SECURE BOOT) ЗАГРУЗЧИК НЕ ЧИТАЕТ ДИСК NTFS, ПОЭТОМУ ЯДРО МАТРЁШКИ КОПИРУЕТСЯ НА РАЗДЕЛ EFI. "
    L"ЕСЛИ ТАМ НЕ ХВАТИТ МЕСТА, ПРИДЁТСЯ ВЫКЛЮЧИТЬ SECURE BOOT В НАСТРОЙКАХ UEFI ИЛИ ЗАПИСАТЬ ISO НА ФЛЕШКУ. "
    L"ВЫКЛЮЧЕНИЕ SECURE BOOT ПРИ ВКЛЮЧЁННОМ BITLOCKER ВЫЗОВЕТ ЗАПРОС КЛЮЧА ВОССТАНОВЛЕНИЯ.";
static const wchar_t *T_INSTALL_HINT =
    L"Подсказка: в режиме установки сначала может открыться окно первого запуска Матрёшки поверх установщика. Закройте его, под ним будет установщик.";
static const wchar_t *T_INSTALL =
    L"ВНИМАНИЕ! РЕЖИМ УСТАНОВКИ. УСТАНОВЩИК МОЖЕТ СТЕРЕТЬ ДИСК С WINDOWS И ВСЕ ФАЙЛЫ, ЕСЛИ ВЫБРАТЬ НЕ ТОТ ВАРИАНТ "
    L"(«СТЕРЕТЬ ДИСК», «ЗАМЕНИТЬ РАЗДЕЛ»). СДЕЛАЙТЕ ПОЛНУЮ КОПИЮ ВАЖНЫХ ФАЙЛОВ НА ДРУГОЙ НОСИТЕЛЬ.";

static const char STUB[] = "configfile ($root)/EFI/Matryoshka/grub.cfg\n";

static HWND g_wnd, g_edit, g_info, g_status, g_prog, g_btnJoin, g_btnBoot, g_btnRemove, g_chkIso, g_bitl, g_warn, g_live, g_inst, g_fwinfo;
static HFONT g_font, g_bold;
static HBRUSH g_bg;
static wchar_t g_dir[MAX_PATH];
static char g_ver[64];
static int g_nparts;
static uint64_t g_total;
static int g_have_sums;
static wchar_t g_found_iso[MAX_PATH];
static wchar_t g_target_drive[4];
static wchar_t g_target_iso[MAX_PATH];
static int g_fw;
static int g_secure;
static int g_bl_state = -2;
static int g_bl_known;
static char g_bl_out[8192];
static volatile LONG g_busy, g_cancel;

static void u8_to_w(const char *s, wchar_t *w, int n) { MultiByteToWideChar(CP_UTF8, 0, s, -1, w, n); }
static void w_to_u8(const wchar_t *w, char *s, int n) { WideCharToMultiByte(CP_UTF8, 0, w, -1, s, n, NULL, NULL); }

static void set_status(const wchar_t *s) { SetWindowTextW(g_status, s); }

static void sys_path(const wchar_t *rel, wchar_t *out, size_t n)
{
    wchar_t sys[MAX_PATH];
    GetSystemDirectoryW(sys, MAX_PATH);
    _snwprintf(out, n, L"%ls\\%ls", sys, rel);
    out[n - 1] = 0;
}

static int run_capture(const wchar_t *exe_rel, const wchar_t *args, char *out, size_t outsz, DWORD *code)
{
    wchar_t exe[MAX_PATH], cmd[2048];
    SECURITY_ATTRIBUTES sa;
    HANDLE rd = NULL, wr = NULL;
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    size_t used = 0;
    DWORD got;
    sys_path(exe_rel, exe, MAX_PATH);
    _snwprintf(cmd, 2048, L"\"%ls\" %ls", exe, args);
    cmd[2047] = 0;
    if (out && outsz) out[0] = 0;
    *code = (DWORD)-1;
    memset(&sa, 0, sizeof sa);
    sa.nLength = sizeof sa;
    sa.bInheritHandle = TRUE;
    if (!CreatePipe(&rd, &wr, &sa, 0)) return 0;
    SetHandleInformation(rd, HANDLE_FLAG_INHERIT, 0);
    memset(&si, 0, sizeof si);
    si.cb = sizeof si;
    si.dwFlags = STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_HIDE;
    si.hStdOutput = wr;
    si.hStdError = wr;
    si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    if (!CreateProcessW(exe, cmd, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi)) {
        CloseHandle(rd);
        CloseHandle(wr);
        return 0;
    }
    CloseHandle(wr);
    for (;;) {
        char tmp[4096];
        if (!ReadFile(rd, tmp, sizeof tmp, &got, NULL) || got == 0) break;
        if (out && used + 1 < outsz) {
            size_t take = got;
            if (used + take + 1 > outsz) take = outsz - used - 1;
            memcpy(out + used, tmp, take);
            used += take;
            out[used] = 0;
        }
    }
    CloseHandle(rd);
    WaitForSingleObject(pi.hProcess, 120000);
    GetExitCodeProcess(pi.hProcess, code);
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    return 1;
}

static int bcd(const wchar_t *args, char *out, size_t n)
{
    DWORD code;
    char local[4096];
    if (!out) { out = local; n = sizeof local; }
    if (!run_capture(L"bcdedit.exe", args, out, n, &code)) return 0;
    return code == 0;
}

static void query_bitlocker(void)
{
    DWORD code;
    const wchar_t *ps = L"-NoProfile -NonInteractive -ExecutionPolicy Bypass -Command \"Get-CimInstance -Namespace root/cimv2/Security/MicrosoftVolumeEncryption -ClassName Win32_EncryptableVolume -ErrorAction Stop | ForEach-Object { '{0}|{1}|{2}' -f $_.DriveLetter,$_.ConversionStatus,$_.ProtectionStatus }\"";
    g_bl_known = run_capture(L"WindowsPowerShell\\v1.0\\powershell.exe", ps, g_bl_out, sizeof g_bl_out, &code) && code == 0 && strstr(g_bl_out, ":|") != NULL;
}

static int drive_encrypted(wchar_t letter, int *protection)
{
    int c = 0, p = 0;
    *protection = 0;
    if (!g_bl_known) return -1;
    if (!mb_parse_bitlocker(g_bl_out, (char)letter, &c, &p)) return 0;
    *protection = p;
    return c != 0 ? 1 : 0;
}

static int is_ntfs(const wchar_t *root)
{
    wchar_t fs[32];
    if (!GetVolumeInformationW(root, NULL, 0, NULL, NULL, NULL, fs, 32)) return 0;
    return !_wcsicmp(fs, L"NTFS");
}

static uint64_t free_space(const wchar_t *root)
{
    ULARGE_INTEGER a;
    if (!GetDiskFreeSpaceExW(root, &a, NULL, NULL)) return 0;
    return a.QuadPart;
}

static int file_exists(const wchar_t *p)
{
    DWORD a = GetFileAttributesW(p);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

static uint64_t file_size(const wchar_t *p)
{
    WIN32_FILE_ATTRIBUTE_DATA d;
    if (!GetFileAttributesExW(p, GetFileExInfoStandard, &d)) return 0;
    return ((uint64_t)d.nFileSizeHigh << 32) | d.nFileSizeLow;
}

static void system_drive(wchar_t out[4])
{
    wchar_t s[MAX_PATH];
    if (!GetEnvironmentVariableW(L"SystemDrive", s, MAX_PATH) || s[1] != L':') wcscpy(s, L"C:");
    out[0] = (wchar_t)towupper(s[0]);
    out[1] = L':';
    out[2] = 0;
}

static int choose_target(uint64_t need, wchar_t drive[4], int *system_encrypted)
{
    wchar_t sd[4], root[8];
    int prot, enc;
    DWORD mask;
    int i;
    system_drive(sd);
    _snwprintf(root, 8, L"%ls\\", sd);
    enc = drive_encrypted(sd[0], &prot);
    *system_encrypted = enc;
    if (enc != 1 && is_ntfs(root) && free_space(root) > need) { wcscpy(drive, sd); return 1; }
    mask = GetLogicalDrives();
    for (i = 2; i < 26; i++) {
        wchar_t l = (wchar_t)(L'A' + i);
        if (!(mask & (1u << i)) || l == sd[0]) continue;
        _snwprintf(root, 8, L"%lc:\\", l);
        if (GetDriveTypeW(root) != DRIVE_FIXED) continue;
        if (drive_encrypted(l, &prot) == 1) continue;
        if (!is_ntfs(root) || free_space(root) <= need) continue;
        drive[0] = l;
        drive[1] = L':';
        drive[2] = 0;
        return 1;
    }
    return 0;
}

static void make_target_iso(void)
{
    char iso[128];
    wchar_t wiso[128];
    g_target_iso[0] = 0;
    if (!g_ver[0] || !g_target_drive[0]) return;
    mb_iso_name(g_ver, iso, sizeof iso);
    u8_to_w(iso, wiso, 128);
    _snwprintf(g_target_iso, MAX_PATH, L"%ls\\Matryoshka\\%ls", g_target_drive, wiso);
}

static int scan_folder(const wchar_t *dir)
{
    wchar_t pat[MAX_PATH];
    WIN32_FIND_DATAW fd;
    HANDLE h;
    char best[64] = "";
    char name[512], ver[64];
    int idx, seen[MAXPARTS], i;
    g_ver[0] = 0;
    g_nparts = 0;
    g_total = 0;
    g_have_sums = 0;
    g_found_iso[0] = 0;
    _snwprintf(pat, MAX_PATH, L"%ls\\matryoshka-os-*", dir);
    h = FindFirstFileW(pat, &fd);
    if (h == INVALID_HANDLE_VALUE) return 0;
    do {
        w_to_u8(fd.cFileName, name, sizeof name);
        if ((mb_parse_part_name(name, ver, sizeof ver, &idx) && idx == 0) || mb_parse_iso_name(name, ver, sizeof ver))
            if (!best[0] || mb_vercmp(ver, best) > 0) strcpy(best, ver);
    } while (FindNextFileW(h, &fd));
    FindClose(h);
    if (!best[0]) return 0;
    strcpy(g_ver, best);
    memset(seen, 0, sizeof seen);
    for (i = 0; i < MAXPARTS; i++) {
        char pn[128];
        wchar_t wpn[128], full[MAX_PATH];
        mb_part_name(g_ver, i, pn, sizeof pn);
        u8_to_w(pn, wpn, 128);
        _snwprintf(full, MAX_PATH, L"%ls\\%ls", dir, wpn);
        if (!file_exists(full)) break;
        g_total += file_size(full);
        g_nparts++;
    }
    {
        wchar_t s[MAX_PATH];
        char iso[128];
        wchar_t wiso[128];
        _snwprintf(s, MAX_PATH, L"%ls\\SHA256SUMS", dir);
        g_have_sums = file_exists(s);
        mb_iso_name(g_ver, iso, sizeof iso);
        u8_to_w(iso, wiso, 128);
        _snwprintf(s, MAX_PATH, L"%ls\\%ls", dir, wiso);
        if (file_exists(s)) wcscpy(g_found_iso, s);
    }
    return g_nparts > 0 || g_found_iso[0];
}

static int auto_find(void)
{
    wchar_t exe[MAX_PATH], *slash;
    PWSTR dl = NULL;
    DWORD mask;
    int i;
    GetModuleFileNameW(NULL, exe, MAX_PATH);
    slash = wcsrchr(exe, L'\\');
    if (slash) *slash = 0;
    if (scan_folder(exe)) { wcscpy(g_dir, exe); return 1; }
    if (SUCCEEDED(SHGetKnownFolderPath(&FOLDERID_Downloads, 0, NULL, &dl)) && dl) {
        int ok = scan_folder(dl);
        if (ok) wcsncpy(g_dir, dl, MAX_PATH - 1);
        CoTaskMemFree(dl);
        if (ok) return 1;
    }
    mask = GetLogicalDrives();
    for (i = 2; i < 26; i++) {
        wchar_t d[MAX_PATH];
        if (!(mask & (1u << i))) continue;
        _snwprintf(d, MAX_PATH, L"%lc:\\Matryoshka", (wchar_t)(L'A' + i));
        if (scan_folder(d)) { wcscpy(g_dir, d); return 1; }
    }
    return 0;
}

static const wchar_t *fw_name(void)
{
    if (g_fw == 2) return g_secure ? L"UEFI, безопасная загрузка (Secure Boot) включена" : L"UEFI, безопасная загрузка (Secure Boot) выключена";
    if (g_fw == 1) return L"BIOS / Legacy (CSM, MBR)";
    return L"не удалось определить";
}

static void detect_firmware(void)
{
    typedef BOOL(WINAPI * gft_t)(DWORD *);
    gft_t f = (gft_t)(void *)GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "GetFirmwareType");
    DWORD t = 0, v = 0, sz = sizeof v;
    g_fw = 0;
    if (f && f(&t)) g_fw = (t == 2) ? 2 : (t == 1 ? 1 : 0);
    if (!g_fw) {
        GetFirmwareEnvironmentVariableW(L"", L"{00000000-0000-0000-0000-000000000000}", NULL, 0);
        g_fw = GetLastError() == ERROR_INVALID_FUNCTION ? 1 : 2;
    }
    g_secure = 0;
    if (RegGetValueW(HKEY_LOCAL_MACHINE, L"SYSTEM\\CurrentControlSet\\Control\\SecureBoot\\State", L"UEFISecureBootEnabled", RRF_RT_REG_DWORD, NULL, &v, &sz) == ERROR_SUCCESS)
        g_secure = v != 0;
}

static const wchar_t *vendor_key(wchar_t *vendor, size_t vn)
{
    static const struct { const wchar_t *k; const wchar_t *v; } t[] = {
        {L"acer", L"F12"}, {L"asus", L"F8 (настольные) или Esc (ноутбуки)"}, {L"dell", L"F12"},
        {L"hewlett", L"Esc, затем F9"}, {L"hp", L"Esc, затем F9"}, {L"lenovo", L"F12 (или Fn+F12, или кнопка Novo)"},
        {L"msi", L"F11"}, {L"micro-star", L"F11"}, {L"gigabyte", L"F12"}, {L"asrock", L"F11"},
        {L"samsung", L"F10 или Esc"}, {L"sony", L"F11 или кнопка Assist"}, {L"toshiba", L"F12"}, {L"dynabook", L"F12"},
        {L"huawei", L"F12"}, {L"honor", L"F12"}, {L"xiaomi", L"F12"}, {L"timi", L"F12"}, {L"fujitsu", L"F12"},
        {L"medion", L"F10"}, {L"packard", L"F12"}, {L"intel", L"F10"}, {L"biostar", L"F9"}, {L"zotac", L"F8"}
    };
    DWORD sz = (DWORD)(vn * sizeof(wchar_t));
    wchar_t low[256];
    size_t i;
    vendor[0] = 0;
    RegGetValueW(HKEY_LOCAL_MACHINE, L"HARDWARE\\DESCRIPTION\\System\\BIOS", L"SystemManufacturer", RRF_RT_REG_SZ, NULL, vendor, &sz);
    wcsncpy(low, vendor, 255);
    low[255] = 0;
    for (i = 0; low[i]; i++) low[i] = (wchar_t)towlower(low[i]);
    for (i = 0; i < sizeof t / sizeof t[0]; i++) if (wcsstr(low, t[i].k)) return t[i].v;
    return NULL;
}

static void boot_menu_hint(wchar_t *out, size_t n)
{
    wchar_t vendor[256];
    const wchar_t *k = vendor_key(vendor, 256);
    if (k)
        _snwprintf(out, n, L"Если компьютер всё равно загрузит Windows, значит прошивка не выполнила разовую загрузку. Тогда при включении жмите %ls (производитель: %ls) и в меню загрузки выберите «Matryoshka».", k, vendor);
    else
        _snwprintf(out, n, L"Если компьютер всё равно загрузит Windows, значит прошивка не выполнила разовую загрузку. Тогда при включении жмите клавишу меню загрузки (обычно F12, F11, F10, F9, F8 или Esc; у HP — Esc, затем F9) и выберите «Matryoshka».");
    out[n - 1] = 0;
}

static void update_info(void)
{
    wchar_t s[1400], wver[64], drv[160], hint[600];
    int sysenc = -1, prot = 0;
    uint64_t need = g_total ? g_total : (g_found_iso[0] ? file_size(g_found_iso) : 0);
    u8_to_w(g_ver, wver, 64);
    if (g_ver[0] && choose_target(need + (200ull << 20), g_target_drive, &sysenc)) {
        _snwprintf(drv, 160, L"ISO будет лежать в %ls\\Matryoshka\\", g_target_drive);
    } else {
        g_target_drive[0] = 0;
        _snwprintf(drv, 160, L"Нет подходящего диска NTFS без шифрования с местом под ISO");
    }
    make_target_iso();
    if (!g_ver[0])
        _snwprintf(s, 1400, L"Части образа не найдены. Укажите папку, где лежат файлы matryoshka-os-…-amd64.iso.part00, part01 и SHA256SUMS.");
    else
        _snwprintf(s, 1400, L"Версия: %ls. Частей: %d (%.2f ГБ). SHA256SUMS: %ls.%ls\r\n%ls.%ls",
                   wver, g_nparts, (double)g_total / 1073741824.0, g_have_sums ? L"есть" : L"нет",
                   g_found_iso[0] ? L" Найден готовый ISO." : L"", drv,
                   (g_target_iso[0] && file_exists(g_target_iso)) ? L"\r\nISO уже собран и проверен: можно перезагружаться." : L"");
    s[1399] = 0;
    SetWindowTextW(g_info, s);
    system_drive(drv);
    {
        int e = drive_encrypted(drv[0], &prot);
        g_bl_state = e;
        if (e == 1 || prot) { SetWindowTextW(g_bitl, T_BITLOCKER); ShowWindow(g_bitl, SW_SHOW); }
        else if (e < 0) { SetWindowTextW(g_bitl, T_BITLOCKER_UNKNOWN); ShowWindow(g_bitl, SW_SHOW); }
        else ShowWindow(g_bitl, SW_HIDE);
    }
    hint[0] = 0;
    if (g_fw == 2) boot_menu_hint(hint, 600);
    _snwprintf(s, 1400, L"Тип прошивки: %ls.%ls %ls", fw_name(), (g_fw == 2 && g_secure) ? L" Ядро Матрёшки (около 130 МБ) будет скопировано на раздел EFI." : L"", hint);
    s[1399] = 0;
    SetWindowTextW(g_fwinfo, s);
    (void)sysenc;
}

typedef struct {
    HANDLE in[MAXPARTS];
    HANDLE out;
    uint64_t total;
    int last;
} jctx;

static int64_t j_read(void *c, int part, void *buf, size_t len)
{
    jctx *j = (jctx *)c;
    DWORD got = 0;
    if (!ReadFile(j->in[part], buf, (DWORD)len, &got, NULL)) return -1;
    return got;
}

static int j_write(void *c, const void *buf, size_t len)
{
    jctx *j = (jctx *)c;
    const char *p = (const char *)buf;
    while (len) {
        DWORD w = 0;
        if (!WriteFile(j->out, p, (DWORD)len, &w, NULL) || !w) return 1;
        p += w;
        len -= w;
    }
    return 0;
}

static void j_prog(void *c, uint64_t done)
{
    jctx *j = (jctx *)c;
    int pm = j->total ? (int)(done * 1000 / j->total) : 0;
    if (pm != j->last) { j->last = pm; PostMessageW(g_wnd, WM_APP_PROG, (WPARAM)pm, 0); }
}

static int j_cancel(void *c) { (void)c; return g_cancel != 0; }

static char *read_text(const wchar_t *path)
{
    HANDLE h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    DWORD sz, got = 0;
    char *b;
    if (h == INVALID_HANDLE_VALUE) return NULL;
    sz = GetFileSize(h, NULL);
    if (sz == INVALID_FILE_SIZE || sz > (16u << 20)) { CloseHandle(h); return NULL; }
    b = (char *)malloc(sz + 1);
    if (b && !ReadFile(h, b, sz, &got, NULL)) got = 0;
    if (b) b[got] = 0;
    CloseHandle(h);
    return b;
}

static void done_msg(int ok, const wchar_t *fmt, ...)
{
    wchar_t *m = (wchar_t *)malloc(2048 * sizeof(wchar_t));
    va_list ap;
    va_start(ap, fmt);
    _vsnwprintf(m, 2048, fmt, ap);
    va_end(ap);
    m[2047] = 0;
    PostMessageW(g_wnd, WM_APP_DONE, (WPARAM)ok, (LPARAM)m);
}

static DWORD WINAPI join_thread(LPVOID unused)
{
    jctx j;
    mb_join_io io;
    mb_join_result res;
    char names[MAXPARTS][128], iso[128];
    const char *pn[MAXPARTS];
    wchar_t tmp[MAX_PATH], dir[MAX_PATH], sums_path[MAX_PATH];
    char *sums;
    uint8_t *buf;
    int i, n, only_iso, same;
    (void)unused;
    memset(&j, 0, sizeof j);
    mb_iso_name(g_ver, iso, sizeof iso);
    only_iso = g_nparts == 0;
    n = only_iso ? 1 : g_nparts;
    same = only_iso && !_wcsicmp(g_found_iso, g_target_iso);
    _snwprintf(sums_path, MAX_PATH, L"%ls\\SHA256SUMS", g_dir);
    sums = read_text(sums_path);
    for (i = 0; i < n; i++) {
        wchar_t wn[128], full[MAX_PATH];
        if (only_iso) { strcpy(names[i], iso); wcscpy(full, g_found_iso); }
        else {
            mb_part_name(g_ver, i, names[i], sizeof names[i]);
            u8_to_w(names[i], wn, 128);
            _snwprintf(full, MAX_PATH, L"%ls\\%ls", g_dir, wn);
        }
        pn[i] = names[i];
        j.in[i] = CreateFileW(full, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_FLAG_SEQUENTIAL_SCAN, NULL);
        if (j.in[i] == INVALID_HANDLE_VALUE) {
            int k;
            for (k = 0; k < i; k++) CloseHandle(j.in[k]);
            free(sums);
            done_msg(0, L"Не удалось открыть файл %ls.", full);
            return 0;
        }
        j.total += file_size(full);
    }
    _snwprintf(dir, MAX_PATH, L"%ls\\Matryoshka", g_target_drive);
    CreateDirectoryW(dir, NULL);
    _snwprintf(tmp, MAX_PATH, L"%ls.partial", g_target_iso);
    j.out = INVALID_HANDLE_VALUE;
    if (!same) {
        j.out = CreateFileW(tmp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_FLAG_SEQUENTIAL_SCAN, NULL);
        if (j.out == INVALID_HANDLE_VALUE) {
            for (i = 0; i < n; i++) CloseHandle(j.in[i]);
            free(sums);
            done_msg(0, L"Не удалось создать файл %ls.", tmp);
            return 0;
        }
    }
    memset(&io, 0, sizeof io);
    io.ctx = &j;
    io.read = j_read;
    io.write = same ? NULL : j_write;
    io.progress = j_prog;
    io.cancelled = j_cancel;
    j.last = -1;
    buf = (uint8_t *)malloc(4u << 20);
    mb_join(&io, n, pn, sums, iso, buf, 4u << 20, &res);
    free(buf);
    for (i = 0; i < n; i++) CloseHandle(j.in[i]);
    if (!same) CloseHandle(j.out);
    free(sums);
    if (res.code < 0) {
        wchar_t bad[128] = L"";
        if (!same) DeleteFileW(tmp);
        if (res.bad_part >= 0) u8_to_w(names[res.bad_part], bad, 128);
        if (res.code == MBJ_ERR_PART_SUM) done_msg(0, L"ЧАСТЬ %ls ПОВРЕЖДЕНА: КОНТРОЛЬНАЯ СУММА НЕ СОВПАЛА. Скачайте эту часть заново и повторите.", bad);
        else if (res.code == MBJ_ERR_ISO_SUM) done_msg(0, L"КОНТРОЛЬНАЯ СУММА СОБРАННОГО ISO НЕ СОВПАЛА С SHA256SUMS. Скачайте части и SHA256SUMS заново из одного релиза.");
        else if (res.code == MBJ_ERR_READ) done_msg(0, L"Ошибка чтения файла %ls.", bad);
        else if (res.code == MBJ_ERR_WRITE) done_msg(0, L"Ошибка записи ISO. Проверьте свободное место на диске %ls.", g_target_drive);
        else done_msg(0, L"Сборка отменена.");
        return 0;
    }
    if (!same) {
        if (!MoveFileExW(tmp, g_target_iso, MOVEFILE_REPLACE_EXISTING)) {
            DeleteFileW(tmp);
            done_msg(0, L"Не удалось переименовать готовый ISO в %ls.", g_target_iso);
            return 0;
        }
    }
    if (res.code == MBJ_OK) done_msg(1, L"Готово: ISO собран и проверен, контрольные суммы совпали.\r\n%ls", g_target_iso);
    else done_msg(1, L"ISO собран, но ПРОВЕРИТЬ ЕГО НЕЧЕМ: рядом нет файла SHA256SUMS с суммами.\r\n%ls", g_target_iso);
    return 0;
}

static void set_busy(int b)
{
    g_busy = b;
    SetWindowTextW(g_btnJoin, b ? L"Отменить" : L"1. Собрать и проверить ISO");
    EnableWindow(g_btnBoot, !b);
    EnableWindow(g_btnRemove, !b);
    EnableWindow(GetDlgItem(g_wnd, ID_BROWSE), !b);
}

static void start_join(void)
{
    wchar_t msg[1600];
    HANDLE th;
    if (g_busy) { InterlockedExchange(&g_cancel, 1); return; }
    if (!g_ver[0]) { MessageBoxW(g_wnd, L"В выбранной папке нет частей образа Матрёшки.", T_TITLE, MB_ICONINFORMATION); return; }
    if (!g_target_drive[0]) {
        MessageBoxW(g_wnd, L"Не найден диск NTFS без шифрования BitLocker, на котором хватает места под ISO. Загрузчик Матрёшки не умеет читать зашифрованный диск, поэтому загрузиться без флешки не получится. Освободите место или запишите ISO на флешку.", T_TITLE, MB_ICONWARNING);
        return;
    }
    if (!g_have_sums && MessageBoxW(g_wnd, L"Рядом с частями нет файла SHA256SUMS, поэтому проверить образ не получится. Всё равно собрать?", T_TITLE, MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2) != IDYES) return;
    _snwprintf(msg, 1600, L"%ls\r\n\r\nISO будет собран в %ls. Продолжить?", T_WARN, g_target_iso);
    msg[1599] = 0;
    if (MessageBoxW(g_wnd, msg, T_TITLE, MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2) != IDYES) return;
    g_cancel = 0;
    set_busy(1);
    SendMessageW(g_prog, PBM_SETPOS, 0, 0);
    set_status(g_nparts ? L"Собираю ISO из частей и проверяю суммы…" : L"Проверяю готовый ISO…");
    th = CreateThread(NULL, 0, join_thread, NULL, 0, NULL);
    if (th) CloseHandle(th);
    else { set_busy(0); set_status(L"Не удалось запустить сборку."); }
}

typedef struct { HANDLE h; } isoctx;

static int iso_rd(void *c, uint64_t off, void *buf, size_t len)
{
    isoctx *x = (isoctx *)c;
    LARGE_INTEGER li;
    DWORD got = 0;
    li.QuadPart = (LONGLONG)off;
    if (!SetFilePointerEx(x->h, li, NULL, FILE_BEGIN)) return 1;
    if (!ReadFile(x->h, buf, (DWORD)len, &got, NULL) || got != len) return 1;
    return 0;
}

static char *iso_get(HANDLE h, const char *path, size_t *len)
{
    isoctx x;
    uint64_t off, sz;
    char *b;
    x.h = h;
    if (!mb_iso_find(iso_rd, &x, path, &off, &sz) || sz > (64u << 20)) return NULL;
    b = (char *)malloc((size_t)sz + 1);
    if (!b) return NULL;
    if (iso_rd(&x, off, b, (size_t)sz)) { free(b); return NULL; }
    b[sz] = 0;
    *len = (size_t)sz;
    return b;
}

static int write_all(const wchar_t *path, const void *data, size_t len)
{
    HANDLE h = CreateFileW(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    DWORD w = 0;
    int ok;
    if (h == INVALID_HANDLE_VALUE) return 0;
    ok = WriteFile(h, data, (DWORD)len, &w, NULL) && w == len;
    ok = FlushFileBuffers(h) && ok;
    CloseHandle(h);
    return ok;
}

static const void *res_data(int id, DWORD *len)
{
    HRSRC r = FindResourceW(NULL, MAKEINTRESOURCEW(id), (LPCWSTR)RT_RCDATA);
    HGLOBAL g;
    if (!r) return NULL;
    g = LoadResource(NULL, r);
    *len = SizeofResource(NULL, r);
    return g ? LockResource(g) : NULL;
}

static int same_content(const wchar_t *path, const void *data, DWORD len)
{
    HANDLE h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    char *b;
    DWORD got = 0;
    int eq;
    if (h == INVALID_HANDLE_VALUE) return 0;
    if (GetFileSize(h, NULL) != len) { CloseHandle(h); return 0; }
    b = (char *)malloc(len ? len : 1);
    eq = b && ReadFile(h, b, len, &got, NULL) && got == len && !memcmp(b, data, len);
    free(b);
    CloseHandle(h);
    return eq;
}

static int esp_mount(wchar_t letter[4])
{
    DWORD mask = GetLogicalDrives(), code;
    wchar_t args[32];
    char out[2048];
    int i;
    for (i = 25; i >= 3; i--) if (!(mask & (1u << i))) break;
    if (i < 3) return 0;
    letter[0] = (wchar_t)(L'A' + i);
    letter[1] = L':';
    letter[2] = 0;
    _snwprintf(args, 32, L"%ls /S", letter);
    if (!run_capture(L"mountvol.exe", args, out, sizeof out, &code) || code != 0) return 0;
    return 1;
}

static void esp_unmount(const wchar_t *letter)
{
    DWORD code;
    wchar_t args[32];
    char out[1024];
    _snwprintf(args, 32, L"%ls /D", letter);
    run_capture(L"mountvol.exe", args, out, sizeof out, &code);
}

static int remove_bcd_entries(void)
{
    static char out[65536];
    char guids[16][40];
    int n = 0, i, removed = 0;
    if (bcd(L"/enum firmware", out, sizeof out) || out[0]) n += mb_bcd_find_entries(out, "\\Matryoshka\\", guids, 16);
    if (bcd(L"/enum all", out, sizeof out) || out[0]) {
        char more[16][40];
        int m = mb_bcd_find_entries(out, "\\Matryoshka\\", more, 16), k, d;
        for (k = 0; k < m && n < 16; k++) {
            for (d = 0, i = 0; i < n; i++) if (!_stricmp(guids[i], more[k])) d = 1;
            if (!d) memcpy(guids[n++], more[k], 40);
        }
    }
    for (i = 0; i < n; i++) {
        wchar_t args[96], g[40];
        u8_to_w(guids[i], g, 40);
        _snwprintf(args, 96, L"/delete %ls", g);
        if (bcd(args, NULL, 0)) removed++;
    }
    return removed;
}

static int esp_remove_files(void)
{
    wchar_t l[4], p[MAX_PATH];
    static const wchar_t *files[] = {L"shimx64.efi", L"grubx64.efi", L"grub.cfg", L"vmlinuz", L"initrd.img"};
    size_t i;
    if (!esp_mount(l)) return 0;
    _snwprintf(p, MAX_PATH, L"%ls\\boot\\grub\\grub.cfg", l);
    if (same_content(p, STUB, (DWORD)strlen(STUB))) {
        DeleteFileW(p);
        _snwprintf(p, MAX_PATH, L"%ls\\boot\\grub", l);
        RemoveDirectoryW(p);
        _snwprintf(p, MAX_PATH, L"%ls\\boot", l);
        RemoveDirectoryW(p);
    }
    for (i = 0; i < sizeof files / sizeof files[0]; i++) {
        _snwprintf(p, MAX_PATH, L"%ls\\EFI\\Matryoshka\\%ls", l, files[i]);
        DeleteFileW(p);
    }
    _snwprintf(p, MAX_PATH, L"%ls\\EFI\\Matryoshka", l);
    RemoveDirectoryW(p);
    esp_unmount(l);
    return 1;
}

static int iso_copy(HANDLE h, const char *path, const wchar_t *dest, uint64_t *size_out)
{
    isoctx x;
    uint64_t off, sz, done = 0;
    HANDLE o;
    char *buf;
    int ok = 1;
    x.h = h;
    if (!mb_iso_find(iso_rd, &x, path, &off, &sz)) return 0;
    if (size_out) *size_out = sz;
    if (!dest) return 1;
    o = CreateFileW(dest, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (o == INVALID_HANDLE_VALUE) return 0;
    buf = (char *)malloc(1u << 20);
    while (ok && buf && done < sz) {
        DWORD chunk = (DWORD)((sz - done) > (1u << 20) ? (1u << 20) : (sz - done)), w = 0;
        ok = !iso_rd(&x, off + done, buf, chunk) && WriteFile(o, buf, chunk, &w, NULL) && w == chunk;
        done += chunk;
    }
    ok = ok && buf && FlushFileBuffers(o);
    free(buf);
    CloseHandle(o);
    if (!ok) DeleteFileW(dest);
    return ok;
}

static int find_live_files(HANDLE iso, char *kpath, char *ipath, size_t n)
{
    size_t len = 0;
    char *isocfg = iso_get(iso, "/boot/grub/grub.cfg", &len);
    mb_entry live, inst;
    int m;
    if (!isocfg) return 0;
    m = mb_cfg_extract(isocfg, &live, &inst);
    free(isocfg);
    if (!(m & 1)) return 0;
    snprintf(kpath, n, "%s", live.linux_path);
    snprintf(ipath, n, "%s", live.initrd_path);
    return 1;
}

static int install_uefi(HANDLE iso, const char *cfg, int esp_kernel, wchar_t *err, size_t en)
{
    size_t shim_len = 0, grub_len = 0;
    char *shim = iso_get(iso, "/EFI/boot/bootx64.efi", &shim_len);
    char *grub = iso_get(iso, "/EFI/boot/grubx64.efi", &grub_len);
    wchar_t l[4], p[MAX_PATH], args[256], g[40];
    char out[4096], guid[40];
    int ok = 0;
    if (!shim || !grub || shim[0] != 'M' || grub[0] != 'M') { _snwprintf(err, en, L"В ISO не найдены загрузчики EFI/boot/bootx64.efi и grubx64.efi."); goto done; }
    if (!esp_mount(l)) { _snwprintf(err, en, L"Не удалось подключить системный раздел EFI (mountvol /S)."); goto done; }
    _snwprintf(p, MAX_PATH, L"%ls\\", l);
    {
        uint64_t need = shim_len + grub_len + (2u << 20), ks = 0, is = 0;
        char kp[200], ip[200];
        if (esp_kernel) {
            if (!find_live_files(iso, kp, ip, sizeof kp) || !iso_copy(iso, kp, NULL, &ks) || !iso_copy(iso, ip, NULL, &is)) {
                esp_unmount(l);
                _snwprintf(err, en, L"В ISO не найдены ядро и initrd.");
                goto done;
            }
            need += ks + is + (4u << 20);
        }
        if (free_space(p) < need) {
            esp_unmount(l);
            if (esp_kernel)
                _snwprintf(err, en, L"На разделе EFI не хватает места: нужно %u МБ, свободно %u МБ.\r\n\r\n%ls\r\n\r\nЧто можно сделать: выключить безопасную загрузку (Secure Boot) в настройках UEFI и запустить программу снова (тогда ядро не нужно копировать), или записать ISO на флешку.",
                           (unsigned)(need >> 20), (unsigned)(free_space(p) >> 20), T_SECUREBOOT);
            else
                _snwprintf(err, en, L"На разделе EFI не хватает места (нужно около %u МБ).", (unsigned)(need >> 20));
            goto done;
        }
        _snwprintf(p, MAX_PATH, L"%ls\\boot\\grub\\grub.cfg", l);
        if (file_exists(p) && !same_content(p, STUB, (DWORD)strlen(STUB))) {
            esp_unmount(l);
            _snwprintf(err, en, L"На разделе EFI уже есть чужой файл \\boot\\grub\\grub.cfg. Программа его не трогает и не может продолжить.");
            goto done;
        }
        _snwprintf(p, MAX_PATH, L"%ls\\EFI\\Matryoshka", l);
        CreateDirectoryW(p, NULL);
        if (esp_kernel) {
            wchar_t kd[MAX_PATH], id[MAX_PATH];
            _snwprintf(kd, MAX_PATH, L"%ls\\EFI\\Matryoshka\\vmlinuz", l);
            _snwprintf(id, MAX_PATH, L"%ls\\EFI\\Matryoshka\\initrd.img", l);
            set_status(L"Копирую ядро и initrd на раздел EFI…");
            if (!iso_copy(iso, kp, kd, NULL) || !iso_copy(iso, ip, id, NULL)) {
                esp_unmount(l);
                esp_remove_files();
                _snwprintf(err, en, L"Не удалось скопировать ядро и initrd на раздел EFI.");
                goto done;
            }
        }
    }
    _snwprintf(p, MAX_PATH, L"%ls\\EFI\\Matryoshka", l);
    CreateDirectoryW(p, NULL);
    _snwprintf(p, MAX_PATH, L"%ls\\EFI\\Matryoshka\\shimx64.efi", l);
    ok = write_all(p, shim, shim_len);
    _snwprintf(p, MAX_PATH, L"%ls\\EFI\\Matryoshka\\grubx64.efi", l);
    ok = ok && write_all(p, grub, grub_len);
    _snwprintf(p, MAX_PATH, L"%ls\\EFI\\Matryoshka\\grub.cfg", l);
    ok = ok && write_all(p, cfg, strlen(cfg));
    _snwprintf(p, MAX_PATH, L"%ls\\boot", l);
    CreateDirectoryW(p, NULL);
    _snwprintf(p, MAX_PATH, L"%ls\\boot\\grub", l);
    CreateDirectoryW(p, NULL);
    _snwprintf(p, MAX_PATH, L"%ls\\boot\\grub\\grub.cfg", l);
    ok = ok && write_all(p, STUB, strlen(STUB));
    esp_unmount(l);
    if (!ok) { esp_remove_files(); _snwprintf(err, en, L"Не удалось записать файлы в \\EFI\\Matryoshka на разделе EFI."); goto done; }
    remove_bcd_entries();
    ok = 0;
    if (!bcd(L"/copy {bootmgr} /d \"Matryoshka\"", out, sizeof out) || !mb_bcd_parse_copy(out, guid)) {
        esp_remove_files();
        _snwprintf(err, en, L"bcdedit не смог создать запись загрузки.");
        goto done;
    }
    u8_to_w(guid, g, 40);
    _snwprintf(args, 256, L"/set %ls path \\EFI\\Matryoshka\\shimx64.efi", g);
    ok = bcd(args, NULL, 0);
    _snwprintf(args, 256, L"/set {fwbootmgr} displayorder %ls /addlast", g);
    ok = ok && bcd(args, NULL, 0);
    _snwprintf(args, 256, L"/set {fwbootmgr} bootsequence %ls", g);
    ok = ok && bcd(args, NULL, 0);
    if (ok) {
        static char en_out[32768];
        ok = bcd(L"/enum {fwbootmgr}", en_out, sizeof en_out) && strstr(en_out, guid) != NULL;
    }
    if (!ok) {
        remove_bcd_entries();
        esp_remove_files();
        _snwprintf(err, en, L"bcdedit не смог настроить разовую загрузку. Изменения отменены.");
        goto done;
    }
    ok = 1;
done:
    free(shim);
    free(grub);
    return ok;
}

static void remove_bios_files(const wchar_t *drive)
{
    wchar_t p[MAX_PATH];
    DWORD len = 0;
    const void *g2 = res_data(IDR_G2LDR, &len);
    _snwprintf(p, MAX_PATH, L"%ls\\g2ldr", drive);
    if (g2 && same_content(p, g2, len)) DeleteFileW(p);
    _snwprintf(p, MAX_PATH, L"%ls\\Matryoshka\\g2ldr.mbr", drive);
    DeleteFileW(p);
    _snwprintf(p, MAX_PATH, L"%ls\\Matryoshka\\grub.cfg", drive);
    DeleteFileW(p);
}

static int install_bios(const char *cfg, wchar_t *err, size_t en)
{
    DWORD g2len = 0, mbrlen = 0;
    const void *g2 = res_data(IDR_G2LDR, &g2len);
    const void *mbr = res_data(IDR_G2LDRMBR, &mbrlen);
    wchar_t p[MAX_PATH], args[256], g[40];
    char out[4096], guid[40];
    int ok;
    if (!g2 || !mbr) { _snwprintf(err, en, L"В программе нет загрузчика для BIOS."); return 0; }
    _snwprintf(p, MAX_PATH, L"%ls\\g2ldr", g_target_drive);
    if (file_exists(p) && !same_content(p, g2, g2len)) {
        _snwprintf(err, en, L"В корне диска %ls уже есть чужой файл g2ldr. Программа его не трогает. Переименуйте его сами, если он не нужен.", g_target_drive);
        return 0;
    }
    ok = write_all(p, g2, g2len);
    _snwprintf(p, MAX_PATH, L"%ls\\Matryoshka\\g2ldr.mbr", g_target_drive);
    ok = ok && write_all(p, mbr, mbrlen);
    _snwprintf(p, MAX_PATH, L"%ls\\Matryoshka\\grub.cfg", g_target_drive);
    ok = ok && write_all(p, cfg, strlen(cfg));
    if (!ok) { remove_bios_files(g_target_drive); _snwprintf(err, en, L"Не удалось записать файлы загрузчика на диск %ls.", g_target_drive); return 0; }
    remove_bcd_entries();
    if (!bcd(L"/create /d \"Matryoshka\" /application bootsector", out, sizeof out) || !mb_bcd_parse_copy(out, guid)) {
        remove_bios_files(g_target_drive);
        _snwprintf(err, en, L"bcdedit не смог создать запись загрузки.");
        return 0;
    }
    u8_to_w(guid, g, 40);
    _snwprintf(args, 256, L"/set %ls device partition=%ls", g, g_target_drive);
    ok = bcd(args, NULL, 0);
    _snwprintf(args, 256, L"/set %ls path \\Matryoshka\\g2ldr.mbr", g);
    ok = ok && bcd(args, NULL, 0);
    _snwprintf(args, 256, L"/bootsequence %ls", g);
    ok = ok && bcd(args, NULL, 0);
    if (!ok) {
        remove_bcd_entries();
        remove_bios_files(g_target_drive);
        _snwprintf(err, en, L"bcdedit не смог настроить разовую загрузку. Изменения отменены.");
        return 0;
    }
    return 1;
}

static int build_cfg(HANDLE iso, int install, int esp_kernel, char *cfg, size_t cn, wchar_t *err, size_t en)
{
    size_t len = 0;
    char *isocfg = iso_get(iso, "/boot/grub/grub.cfg", &len);
    mb_entry live, inst;
    char rel[256], name[128];
    int m;
    if (!isocfg) { _snwprintf(err, en, L"Не удалось прочитать меню загрузки из ISO."); return 0; }
    m = mb_cfg_extract(isocfg, &live, &inst);
    free(isocfg);
    if (!(m & 1)) { _snwprintf(err, en, L"В меню ISO не найден пункт живой системы."); return 0; }
    inst = live;
    mb_iso_name(g_ver, name, sizeof name);
    snprintf(rel, sizeof rel, "/Matryoshka/%s", name);
    if (!mb_entry_finish(&live, rel, 0) || !mb_entry_finish(&inst, rel, 1) || !mb_grub_cfg(rel, &live, &inst, install, esp_kernel, cfg, cn)) {
        _snwprintf(err, en, L"Не удалось составить меню загрузки.");
        return 0;
    }
    return 1;
}

static int enable_priv(const wchar_t *name)
{
    HANDLE tok;
    TOKEN_PRIVILEGES tp;
    if (!OpenProcessToken(GetCurrentProcess(), TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY, &tok)) return 0;
    memset(&tp, 0, sizeof tp);
    tp.PrivilegeCount = 1;
    tp.Privileges[0].Attributes = SE_PRIVILEGE_ENABLED;
    if (!LookupPrivilegeValueW(NULL, name, &tp.Privileges[0].Luid)) { CloseHandle(tok); return 0; }
    AdjustTokenPrivileges(tok, FALSE, &tp, 0, NULL, NULL);
    CloseHandle(tok);
    return GetLastError() == ERROR_SUCCESS;
}

static void do_boot(void)
{
    static char cfg[16384];
    wchar_t err[1024] = L"", msg[4096], hint[600] = L"";
    int install = SendMessageW(g_inst, BM_GETCHECK, 0, 0) == BST_CHECKED;
    HANDLE iso;
    MEMORYSTATUSEX ms;
    int ok;
    if (g_fw != 1 && g_fw != 2) { MessageBoxW(g_wnd, L"Не удалось определить тип прошивки (UEFI или BIOS). Перезагрузка в Матрёшку недоступна, можно только собрать ISO.", T_TITLE, MB_ICONWARNING); return; }
    if (!g_target_iso[0] || !file_exists(g_target_iso)) { MessageBoxW(g_wnd, L"Сначала нажмите «1. Собрать и проверить ISO».", T_TITLE, MB_ICONINFORMATION); return; }
    _snwprintf(msg, 4096, L"%ls\r\n\r\n%ls%ls%ls%ls\r\n\r\nРежим: %ls. Прошивка: %ls.\r\nWindows останется системой по умолчанию: Матрёшка загрузится один раз.\r\n\r\nПродолжить?",
               T_WARN,
               g_bl_state == 1 ? T_BITLOCKER : (g_bl_state < 0 ? T_BITLOCKER_UNKNOWN : L""),
               g_bl_state != 0 ? L"\r\n\r\n" : L"",
               install ? T_INSTALL : L"",
               install ? L"\r\n" : L"",
               install ? L"установка" : L"живая система", fw_name());
    msg[4095] = 0;
    if (MessageBoxW(g_wnd, msg, T_TITLE, MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2) != IDYES) return;
    if (g_fw == 2 && g_secure && MessageBoxW(g_wnd, T_SECUREBOOT, T_TITLE, MB_OKCANCEL | MB_ICONWARNING) != IDOK) return;
    if (install) {
        ms.dwLength = sizeof ms;
        if (GlobalMemoryStatusEx(&ms) && ms.ullTotalPhys < (7ull << 30) &&
            MessageBoxW(g_wnd, L"Для установки система копируется в память целиком, а здесь меньше 8 ГБ оперативной памяти. Установка может не запуститься. Продолжить?", T_TITLE, MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2) != IDYES)
            return;
        _snwprintf(msg, 4096, L"%ls\r\n\r\n%ls", T_INSTALL, T_INSTALL_HINT);
        msg[4095] = 0;
        if (MessageBoxW(g_wnd, msg, T_TITLE, MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2) != IDYES) return;
    }
    SetCursor(LoadCursor(NULL, IDC_WAIT));
    set_status(L"Готовлю загрузку…");
    iso = CreateFileW(g_target_iso, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (iso == INVALID_HANDLE_VALUE) { set_status(L"Не удалось открыть ISO."); return; }
    {
        int esp_kernel = g_fw == 2 && g_secure;
        ok = build_cfg(iso, install, esp_kernel, cfg, sizeof cfg, err, 1024);
        if (ok && g_fw == 2) ok = install_uefi(iso, cfg, esp_kernel, err, 1024);
        if (ok && g_fw == 1) {
            ok = build_cfg(iso, install, 0, cfg, sizeof cfg, err, 1024) && install_bios(cfg, err, 1024);
        }
    }
    CloseHandle(iso);
    SetCursor(LoadCursor(NULL, IDC_ARROW));
    if (!ok) { set_status(err); MessageBoxW(g_wnd, err, T_TITLE, MB_ICONERROR); return; }
    if (g_fw == 2) boot_menu_hint(hint, 600);
    set_status(L"Разовая загрузка Матрёшки настроена.");
    _snwprintf(msg, 4096, L"Всё готово. При следующей перезагрузке один раз запустится Матрёшка (%ls), через 5 секунд без нажатий. Потом снова будет загружаться Windows.\r\n%ls%ls%ls\r\nОтключите флешки с другими системами: загрузчик может взять меню с них.\r\n\r\n%ls\r\n%ls\r\n\r\nПерезагрузить сейчас?",
               install ? L"установка" : L"живая система",
               install ? T_INSTALL_HINT : L"", install ? L"\r\n" : L"",
               hint, T_WARN, g_bl_state != 0 ? (g_bl_state == 1 ? T_BITLOCKER : T_BITLOCKER_UNKNOWN) : L"");
    msg[4095] = 0;
    if (MessageBoxW(g_wnd, msg, T_TITLE, MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2) == IDYES) {
        enable_priv(SE_SHUTDOWN_NAME);
        if (!ExitWindowsEx(EWX_REBOOT, SHTDN_REASON_MAJOR_OTHER | SHTDN_REASON_FLAG_PLANNED))
            MessageBoxW(g_wnd, L"Не удалось перезагрузить компьютер. Перезагрузите его сами: Матрёшка запустится один раз.", T_TITLE, MB_ICONWARNING);
    }
}

static void do_remove(void)
{
    int del_iso = SendMessageW(g_chkIso, BM_GETCHECK, 0, 0) == BST_CHECKED;
    DWORD mask;
    int i, n;
    wchar_t msg[600];
    if (MessageBoxW(g_wnd, del_iso ? L"Убрать запись Матрёшки из загрузки, её файлы загрузчика и файлы ISO в папках \\Matryoshka на дисках?" : L"Убрать запись Матрёшки из загрузки и её файлы загрузчика? ISO останется на месте.", T_TITLE, MB_YESNO | MB_ICONQUESTION) != IDYES) return;
    SetCursor(LoadCursor(NULL, IDC_WAIT));
    n = remove_bcd_entries();
    if (g_fw == 2) esp_remove_files();
    mask = GetLogicalDrives();
    for (i = 2; i < 26; i++) {
        wchar_t d[4], root[8], pat[MAX_PATH], dir[MAX_PATH];
        WIN32_FIND_DATAW fd;
        HANDLE h;
        if (!(mask & (1u << i))) continue;
        d[0] = (wchar_t)(L'A' + i);
        d[1] = L':';
        d[2] = 0;
        _snwprintf(root, 8, L"%ls\\", d);
        if (GetDriveTypeW(root) != DRIVE_FIXED) continue;
        remove_bios_files(d);
        _snwprintf(dir, MAX_PATH, L"%ls\\Matryoshka", d);
        if (del_iso) {
            _snwprintf(pat, MAX_PATH, L"%ls\\matryoshka-os-*-amd64.iso*", dir);
            h = FindFirstFileW(pat, &fd);
            if (h != INVALID_HANDLE_VALUE) {
                do {
                    char nm[512], v[64];
                    size_t l;
                    w_to_u8(fd.cFileName, nm, sizeof nm);
                    l = strlen(nm);
                    if (l > 8 && !strcmp(nm + l - 8, ".partial")) nm[l - 8] = 0;
                    if (mb_parse_iso_name(nm, v, sizeof v)) {
                        wchar_t f[MAX_PATH];
                        _snwprintf(f, MAX_PATH, L"%ls\\%ls", dir, fd.cFileName);
                        DeleteFileW(f);
                    }
                } while (FindNextFileW(h, &fd));
                FindClose(h);
            }
        }
        RemoveDirectoryW(dir);
    }
    SetCursor(LoadCursor(NULL, IDC_ARROW));
    _snwprintf(msg, 600, L"Готово. Удалено записей загрузки: %d. Windows по-прежнему загружается по умолчанию.", n);
    set_status(msg);
    update_info();
}

static void browse(void)
{
    BROWSEINFOW bi;
    PIDLIST_ABSOLUTE pidl;
    wchar_t path[MAX_PATH];
    memset(&bi, 0, sizeof bi);
    bi.hwndOwner = g_wnd;
    bi.lpszTitle = L"Папка с частями образа Матрёшки";
    bi.ulFlags = BIF_RETURNONLYFSDIRS | BIF_NEWDIALOGSTYLE;
    pidl = SHBrowseForFolderW(&bi);
    if (!pidl) return;
    if (SHGetPathFromIDListW(pidl, path)) {
        wcscpy(g_dir, path);
        SetWindowTextW(g_edit, g_dir);
        scan_folder(g_dir);
        update_info();
    }
    CoTaskMemFree(pidl);
}

static HWND mk(const wchar_t *cls, const wchar_t *txt, DWORD style, int x, int y, int w, int h, int id)
{
    HWND c = CreateWindowExW(0, cls, txt, WS_CHILD | WS_VISIBLE | style, x, y, w, h, g_wnd, (HMENU)(INT_PTR)id, GetModuleHandleW(NULL), NULL);
    SendMessageW(c, WM_SETFONT, (WPARAM)g_font, TRUE);
    return c;
}

static void create_ui(void)
{
    NONCLIENTMETRICSW ncm;
    LOGFONTW lf;
    ncm.cbSize = sizeof ncm;
    SystemParametersInfoW(SPI_GETNONCLIENTMETRICS, sizeof ncm, &ncm, 0);
    g_font = CreateFontIndirectW(&ncm.lfMessageFont);
    lf = ncm.lfMessageFont;
    lf.lfWeight = FW_BOLD;
    g_bold = CreateFontIndirectW(&lf);
    g_warn = mk(L"STATIC", T_WARN, SS_LEFT, 12, 10, 676, 64, 0);
    SendMessageW(g_warn, WM_SETFONT, (WPARAM)g_bold, TRUE);
    g_bitl = mk(L"STATIC", L"", SS_LEFT, 12, 78, 676, 50, 0);
    SendMessageW(g_bitl, WM_SETFONT, (WPARAM)g_bold, TRUE);
    ShowWindow(g_bitl, SW_HIDE);
    mk(L"STATIC", L"Папка с частями образа:", SS_LEFT, 12, 134, 300, 18, 0);
    g_edit = mk(L"EDIT", g_dir, WS_BORDER | ES_AUTOHSCROLL | ES_READONLY, 12, 154, 560, 24, ID_EDIT);
    mk(L"BUTTON", L"Выбрать…", BS_PUSHBUTTON, 580, 153, 108, 26, ID_BROWSE);
    g_info = mk(L"STATIC", L"", SS_LEFT, 12, 186, 676, 66, 0);
    g_btnJoin = mk(L"BUTTON", L"1. Собрать и проверить ISO", BS_PUSHBUTTON, 12, 258, 260, 32, ID_JOIN);
    g_prog = mk(PROGRESS_CLASSW, L"", 0, 284, 264, 404, 20, 0);
    SendMessageW(g_prog, PBM_SETRANGE32, 0, 1000);
    mk(L"STATIC", L"Как запустить Матрёшку:", SS_LEFT, 12, 302, 300, 18, 0);
    g_live = mk(L"BUTTON", L"Живая система (без установки, Windows не трогается)", BS_AUTORADIOBUTTON | WS_GROUP, 24, 322, 600, 22, ID_LIVE);
    g_inst = mk(L"BUTTON", L"Установка (сразу открыть установщик Матрёшки)", BS_AUTORADIOBUTTON, 24, 346, 600, 22, ID_INST);
    SendMessageW(g_live, BM_SETCHECK, BST_CHECKED, 0);
    g_btnBoot = mk(L"BUTTON", L"2. Перезагрузиться в Матрёшку", BS_PUSHBUTTON, 12, 376, 260, 32, ID_BOOT);
    g_fwinfo = mk(L"STATIC", L"", SS_LEFT, 284, 374, 404, 80, 0);
    g_btnRemove = mk(L"BUTTON", L"Убрать Матрёшку из загрузки", BS_PUSHBUTTON, 12, 462, 260, 30, ID_REMOVE);
    g_chkIso = mk(L"BUTTON", L"вместе с файлом ISO", BS_AUTOCHECKBOX, 284, 466, 300, 22, ID_DELISO);
    g_status = mk(L"STATIC", L"", SS_LEFT | SS_SUNKEN, 12, 502, 676, 44, 0);
    mk(L"BUTTON", L"Выход", BS_PUSHBUTTON, 588, 556, 100, 28, ID_EXIT);
}

static LRESULT CALLBACK wndproc(HWND h, UINT m, WPARAM w, LPARAM l)
{
    switch (m) {
    case WM_CREATE:
        g_wnd = h;
        create_ui();
        return 0;
    case WM_CTLCOLORSTATIC:
        if ((HWND)l == g_warn || (HWND)l == g_bitl) {
            SetTextColor((HDC)w, RGB(176, 0, 0));
            SetBkColor((HDC)w, GetSysColor(COLOR_BTNFACE));
            return (LRESULT)g_bg;
        }
        break;
    case WM_COMMAND:
        switch (LOWORD(w)) {
        case ID_BROWSE: browse(); return 0;
        case ID_JOIN: start_join(); return 0;
        case ID_BOOT: do_boot(); return 0;
        case ID_REMOVE: do_remove(); return 0;
        case ID_EXIT: SendMessageW(h, WM_CLOSE, 0, 0); return 0;
        }
        break;
    case WM_APP_PROG:
        SendMessageW(g_prog, PBM_SETPOS, w, 0);
        return 0;
    case WM_APP_DONE: {
        wchar_t *msg = (wchar_t *)l;
        set_busy(0);
        if (w) SendMessageW(g_prog, PBM_SETPOS, 1000, 0);
        set_status(msg);
        update_info();
        MessageBoxW(h, msg, T_TITLE, w ? MB_ICONINFORMATION : MB_ICONERROR);
        free(msg);
        return 0;
    }
    case WM_CLOSE:
        if (g_busy) {
            if (MessageBoxW(h, L"Идёт сборка ISO. Прервать?", T_TITLE, MB_YESNO | MB_ICONQUESTION) != IDYES) return 0;
            InterlockedExchange(&g_cancel, 1);
            Sleep(500);
        }
        DestroyWindow(h);
        return 0;
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, PWSTR cmd, int show)
{
    WNDCLASSEXW wc;
    INITCOMMONCONTROLSEX icc;
    MSG msg;
    RECT r = {0, 0, 700, 596};
    HWND wnd;
    (void)prev;
    (void)cmd;
    CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    icc.dwSize = sizeof icc;
    icc.dwICC = ICC_PROGRESS_CLASS | ICC_STANDARD_CLASSES;
    InitCommonControlsEx(&icc);
    g_bg = GetSysColorBrush(COLOR_BTNFACE);
    detect_firmware();
    query_bitlocker();
    auto_find();
    memset(&wc, 0, sizeof wc);
    wc.cbSize = sizeof wc;
    wc.lpfnWndProc = wndproc;
    wc.hInstance = inst;
    wc.hCursor = LoadCursor(NULL, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)(COLOR_BTNFACE + 1);
    wc.lpszClassName = L"MatryoshkaBoot";
    wc.hIcon = LoadIcon(NULL, IDI_APPLICATION);
    RegisterClassExW(&wc);
    AdjustWindowRect(&r, WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX, FALSE);
    wnd = CreateWindowExW(0, wc.lpszClassName, T_TITLE, WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX,
                          CW_USEDEFAULT, CW_USEDEFAULT, r.right - r.left, r.bottom - r.top, NULL, NULL, inst, NULL);
    if (!wnd) return 1;
    SetWindowTextW(g_edit, g_dir);
    update_info();
    if (g_fw == 1)
        set_status(L"Компьютер загружается в режиме BIOS (Legacy). Матрёшка будет добавлена в загрузчик Windows как разовая запись.");
    else if (g_fw == 2)
        set_status(L"Компьютер загружается в режиме UEFI. Матрёшка будет добавлена как разовая запись UEFI.");
    else
        set_status(L"Тип прошивки не определён: можно только собрать ISO.");
    ShowWindow(wnd, show);
    UpdateWindow(wnd);
    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        if (!IsDialogMessageW(wnd, &msg)) {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }
    CoUninitialize();
    return 0;
}
