#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <wchar.h>

#ifndef EGASP_PYTHON_DLL
#error "EGASP_PYTHON_DLL must be defined by the build script from .python-version"
#endif

typedef int32_t (*version_fn)(void);
typedef int32_t (*query_fn)(int32_t, int32_t, double, double, int32_t, double *);

int wmain(int argc, wchar_t **argv)
{
    if (argc != 2) {
        fwprintf(stderr, L"Usage: egasp_probe.exe <absolute DLL path>\n");
        return 1;
    }
    HMODULE library = LoadLibraryExW(argv[1], NULL, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!library) {
        fwprintf(stderr, L"LoadLibraryExW: %lu\n", GetLastError());
        return 2;
    }
    version_fn version = (version_fn)GetProcAddress(library, "egasp_abi_version");
    query_fn query = (query_fn)GetProcAddress(library, "egasp_query");
    if (!version || !query || version() != 3) {
        fputs("ABI unavailable\n", stderr);
        return 3;
    }
    wchar_t python_path[32768];
    HMODULE python = GetModuleHandleW(EGASP_PYTHON_DLL);
    DWORD length = python ? GetModuleFileNameW(python, python_path, ARRAYSIZE(python_path)) : 0;
    const wchar_t *dll_name = wcsrchr(argv[1], L'\\');
    if (!length || length >= ARRAYSIZE(python_path) || !dll_name ||
        _wcsnicmp(python_path, argv[1], (size_t)(dll_name - argv[1]) + 1) != 0 ||
        _wcsicmp(python_path + (dll_name - argv[1]) + 1, EGASP_PYTHON_DLL) != 0) {
        fputs("Unexpected Python runtime location\n", stderr);
        return 6;
    }

    double value = 0.0;
    int32_t status = query(1, 1, 0.5, 298.15, 2, &value);
    if (status != 1 || !isfinite(value) || fabs(value - 1064.7333959645473) > 1e-10) {
        fprintf(stderr, "Unexpected density: status=%d value=%.12g\n", status, value);
        return 4;
    }
    if (query(1, 1, 0.5, 999.0, 1, &value) != 3 || fabs(value - 1064.7333959645473) > 1e-10) {
        fputs("Invalid input did not preserve output\n", stderr);
        return 5;
    }
    if (query(8, 1, 0.5, 25.0, 1, &value) != 1 || fabs(value - 0.5272704841435676) > 1e-12) {
        fputs("Unexpected mass fraction\n", stderr);
        return 7;
    }
    value = 123.0;
    if (query(1, 1, 0.0, 101.0, 1, &value) != 4 || fabs(value - 123.0) > 1e-12) {
        fputs("Phase-invalid cell did not return NOT_AVAILABLE\n", stderr);
        return 8;
    }
    if (query(10, 1, 0.5, 25.0, 1, &value) != 1 || fabs(value + 289.31945874135585) > 1e-9) {
        fprintf(stderr, "Unexpected entropy: value=%.12g\n", value);
        return 9;
    }
    return 0;
}
