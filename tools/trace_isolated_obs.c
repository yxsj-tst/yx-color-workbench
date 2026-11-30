/* Diagnostic launcher only. Never attaches to an existing process. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <dbghelp.h>
#include <stdio.h>
#include <wchar.h>
#include <stdlib.h>

static FILE *output;
static void module(HANDLE process, HANDLE file, void *base)
{
    wchar_t path[32768] = {0};
    if (file) GetFinalPathNameByHandleW(file, path, 32768, FILE_NAME_NORMALIZED);
    wchar_t *symbol_path = wcsncmp(path, L"\\\\?\\", 4) == 0 ? path + 4 : path;
    DWORD64 loaded = SymLoadModuleExW(process, file, *symbol_path ? symbol_path : NULL, NULL,
                                     (DWORD64)base, 0, NULL, 0);
    fprintf(output, "module base=%p loaded=%llx error=%lu path=%ls\n", base, loaded,
            loaded ? 0 : GetLastError(), path);
}
static void stack(HANDLE process, DWORD tid)
{
    HANDLE thread = OpenThread(THREAD_GET_CONTEXT | THREAD_QUERY_INFORMATION, FALSE, tid);
    CONTEXT context = {0};
    context.ContextFlags = CONTEXT_FULL;
    if (!thread || !GetThreadContext(thread, &context)) {
        fprintf(output, "stack_error=%lu\n", GetLastError());
        if (thread) CloseHandle(thread);
        return;
    }
    STACKFRAME64 frame = {0};
    frame.AddrPC.Offset = context.Rip;
    frame.AddrStack.Offset = context.Rsp;
    frame.AddrFrame.Offset = context.Rbp;
    frame.AddrPC.Mode = frame.AddrStack.Mode = frame.AddrFrame.Mode = AddrModeFlat;
    for (int i = 0; i < 40 && frame.AddrPC.Offset; ++i) {
        IMAGEHLP_MODULE64 module = {0};
        module.SizeOfStruct = sizeof(module);
        BOOL module_ok = SymGetModuleInfo64(process, frame.AddrPC.Offset, &module);
        DWORD module_error = module_ok ? 0 : GetLastError();
        char symbol_buffer[sizeof(SYMBOL_INFO) + MAX_SYM_NAME] = {0};
        SYMBOL_INFO *symbol = (SYMBOL_INFO *)symbol_buffer;
        symbol->SizeOfStruct = sizeof(SYMBOL_INFO);
        symbol->MaxNameLen = MAX_SYM_NAME;
        DWORD64 displacement = 0;
        BOOL named = SymFromAddr(process, frame.AddrPC.Offset, &displacement, symbol);
        fprintf(output, "frame=%d address=%llx module=%s offset=%llx symbol=%s displacement=%llx module_error=%lu symbol_error=%lu\n",
                i, frame.AddrPC.Offset, module.ModuleName,
                frame.AddrPC.Offset - module.BaseOfImage, named ? symbol->Name : "?", displacement,
                module_error, named ? 0 : GetLastError());
        if (!StackWalk64(IMAGE_FILE_MACHINE_AMD64, process, thread, &frame, &context,
                         NULL, SymFunctionTableAccess64, SymGetModuleBase64, NULL)) break;
    }
    CloseHandle(thread);
}

int wmain(int argc, wchar_t **argv)
{
    if (argc != 4 || !getenv("YX_P4_ISOLATED") || strcmp(getenv("YX_P4_ISOLATED"), "1")) return 90;
    /* The executable is fixed relative to this ignored debug launcher. */
    wchar_t launcher[MAX_PATH], host[MAX_PATH], cwd[MAX_PATH];
    GetModuleFileNameW(NULL, launcher, MAX_PATH);
    wchar_t *slash = wcsrchr(launcher, L'\\');
    if (!slash) return 91;
    *slash = 0;
    swprintf_s(cwd, MAX_PATH, L"%s\\obs-33.0.3\\bin\\64bit", launcher);
    swprintf_s(host, MAX_PATH, L"%s\\obs64.exe", cwd);
    output = _wfopen(argv[1], L"wx");
    if (!output) return 92;
    wchar_t command[4096];
    swprintf_s(command, 4096,
        L"\"%s\" --portable --multi --disable-updater --disable-shutdown-check --disable-missing-files-check --profile P4 --collection \"%s\"", host, argv[2]);
    if (wcscmp(argv[3], L"33")) return 93;
    STARTUPINFOW startup = {0};
    PROCESS_INFORMATION info = {0};
    startup.cb = sizeof(startup);
    startup.dwFlags = STARTF_USESHOWWINDOW;
    startup.wShowWindow = SW_HIDE;
    if (!CreateProcessW(host, command, NULL, NULL, FALSE, DEBUG_PROCESS, NULL, cwd, &startup, &info)) {
        fprintf(output, "launch_error=%lu\n", GetLastError());
        fclose(output);
        return 94;
    }
    DebugSetProcessKillOnExit(FALSE);
    fprintf(output, "launched_pid=%lu\n", info.dwProcessId);
    SymSetOptions(SYMOPT_UNDNAME | SYMOPT_FAIL_CRITICAL_ERRORS);
    if (!SymInitialize(info.hProcess, NULL, FALSE)) fprintf(output, "symbols_error=%lu\n", GetLastError());
    DWORD code = 95;
    ULONGLONG start = GetTickCount64();
    while (GetTickCount64() - start < 40000) {
        DEBUG_EVENT event;
        if (!WaitForDebugEvent(&event, 1000)) continue;
        DWORD disposition = DBG_CONTINUE;
        if (event.dwDebugEventCode == CREATE_PROCESS_DEBUG_EVENT) {
            fprintf(output, "create_process pid=%lu tid=%lu main=%d\n", event.dwProcessId,
                    event.dwThreadId, event.dwProcessId == info.dwProcessId);
            if (event.dwProcessId == info.dwProcessId)
                module(info.hProcess, event.u.CreateProcessInfo.hFile, event.u.CreateProcessInfo.lpBaseOfImage);
            else {
                wchar_t path[MAX_PATH] = {0};
                if (event.u.CreateProcessInfo.hFile)
                    GetFinalPathNameByHandleW(event.u.CreateProcessInfo.hFile, path, MAX_PATH, FILE_NAME_NORMALIZED);
                fprintf(output, "child_image pid=%lu path=%ls\n", event.dwProcessId, path);
            }
            if (event.u.CreateProcessInfo.hFile) CloseHandle(event.u.CreateProcessInfo.hFile);
        } else if (event.dwDebugEventCode == LOAD_DLL_DEBUG_EVENT) {
            if (event.dwProcessId == info.dwProcessId) {
                module(info.hProcess, event.u.LoadDll.hFile, event.u.LoadDll.lpBaseOfDll);
            }
            if (event.u.LoadDll.hFile) CloseHandle(event.u.LoadDll.hFile);
        } else if (event.dwDebugEventCode == EXCEPTION_DEBUG_EVENT) {
            DWORD exception = event.u.Exception.ExceptionRecord.ExceptionCode;
            if (exception != EXCEPTION_BREAKPOINT) disposition = DBG_EXCEPTION_NOT_HANDLED;
            if (exception == EXCEPTION_ACCESS_VIOLATION || !event.u.Exception.dwFirstChance) {
                fprintf(output, "exception pid=%lu tid=%lu code=%08lx first=%lu address=%p\n",
                        event.dwProcessId, event.dwThreadId, exception,
                        event.u.Exception.dwFirstChance, event.u.Exception.ExceptionRecord.ExceptionAddress);
                if (event.dwProcessId == info.dwProcessId) stack(info.hProcess, event.dwThreadId);
            }
        } else if (event.dwDebugEventCode == EXIT_PROCESS_DEBUG_EVENT) {
            fprintf(output, "exit_process pid=%lu code=%lu\n", event.dwProcessId, event.u.ExitProcess.dwExitCode);
            if (event.dwProcessId == info.dwProcessId) {
                code = event.u.ExitProcess.dwExitCode;
                ContinueDebugEvent(event.dwProcessId, event.dwThreadId, disposition);
                break;
            }
        }
        fflush(output);
        ContinueDebugEvent(event.dwProcessId, event.dwThreadId, disposition);
    }
    SymCleanup(info.hProcess);
    CloseHandle(info.hThread);
    CloseHandle(info.hProcess);
    fprintf(output, "launcher_return=%lu\n", code);
    fclose(output);
    return (int)code;
}
