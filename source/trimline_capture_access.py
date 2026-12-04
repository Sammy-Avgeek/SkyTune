"""Windows consent and process lifetime for the fixed recording helper."""
import ctypes as c
from ctypes import wintypes as w
import subprocess
import time


class ShellExecuteInfo(c.Structure):
    _fields_ = [("cbSize", w.DWORD), ("fMask", w.ULONG), ("hwnd", w.HWND),
                ("verb", w.LPCWSTR), ("file", w.LPCWSTR), ("parameters", w.LPCWSTR),
                ("directory", w.LPCWSTR), ("show", c.c_int), ("instance", w.HINSTANCE),
                ("idList", c.c_void_p), ("className", w.LPCWSTR), ("classKey", w.HKEY),
                ("hotKey", w.DWORD), ("icon", w.HANDLE), ("process", w.HANDLE)]


class ElevatedRecorder:
    def __init__(self, binary, folder, edition, seconds, process=None, process_id=None):
        self.folder = folder
        self.handle = None
        self.kernel = c.WinDLL("kernel32", use_last_error=True)
        self.kernel.GetExitCodeProcess.argtypes = [w.HANDLE, c.POINTER(w.DWORD)]
        self.kernel.GetExitCodeProcess.restype = w.BOOL
        self.kernel.CloseHandle.argtypes = [w.HANDLE]
        self.kernel.CloseHandle.restype = w.BOOL
        shell = c.WinDLL("shell32", use_last_error=True)
        shell.ShellExecuteExW.argtypes = [c.POINTER(ShellExecuteInfo)]
        shell.ShellExecuteExW.restype = w.BOOL
        info = ShellExecuteInfo()
        info.cbSize = c.sizeof(info)
        info.fMask = 0x40 | 0x100 | 0x400
        info.verb = "runas"
        info.file = str(binary)
        target = ["--process", process] if process else ["--edition", edition]
        if process_id:
            target += ['--process-id', str(process_id)]
        info.parameters = subprocess.list2cmdline(["--folder", str(folder), *target, "--seconds", str(seconds)])
        info.directory = str(binary.parent)
        info.show = 0
        ole = c.WinDLL("ole32")
        ole.CoInitializeEx.argtypes = [c.c_void_p, w.DWORD]
        ole.CoInitializeEx.restype = c.c_long
        ole.CoUninitialize.argtypes = []
        ole.CoUninitialize.restype = None
        initialized = ole.CoInitializeEx(None, 6) >= 0
        try:
            if not shell.ShellExecuteExW(c.byref(info)):
                if c.get_last_error() == 1223:
                    raise ValueError("Windows permission was cancelled. You can try recording again.")
                raise ValueError("Windows could not open the recording permission request. Run SkyTune Setup to repair recording support.")
            if not info.process:
                raise ValueError("Windows did not return the recording process.")
            self.handle = info.process
        finally:
            if initialized:
                ole.CoUninitialize()

    def poll(self):
        if not self.handle:
            return self.code
        code = w.DWORD()
        if not self.kernel.GetExitCodeProcess(self.handle, c.byref(code)):
            raise OSError(c.get_last_error(), "Could not check the recording process.")
        if code.value == 259:
            return None
        self.code = code.value
        self.kernel.CloseHandle(self.handle)
        self.handle = None
        return self.code

    def wait(self, timeout):
        deadline = time.monotonic() + timeout
        while self.poll() is None:
            if time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired("SkyTune recorder", timeout)
            time.sleep(.1)
        return self.code

    def kill(self):
        # The helper owns and stops the elevated PresentMon child.
        (self.folder / "cancel").touch()
