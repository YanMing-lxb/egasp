#include <Python.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int wmain(int argc, wchar_t **argv)
{
    wchar_t **python_args = malloc(((size_t)argc + 3) * sizeof(*python_args));
    if (python_args == NULL) {
        fputs("EGASP: cannot allocate command-line arguments.\n", stderr);
        return 1;
    }

    python_args[0] = argv[0];
    python_args[1] = L"-m";
    python_args[2] = L"egasp";
    memcpy(python_args + 3, argv + 1, (size_t)argc * sizeof(*argv));

    int status = Py_Main(argc + 2, python_args);
    free(python_args);
    return status;
}
