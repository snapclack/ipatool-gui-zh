"""Run a single ipatool command with a private console for its masked local prompt.
The GUI sends the local passphrase over stdin only. No Apple login data is requested here.
"""

import ctypes as C
import hashlib
import msvcrt
import os
import subprocess
import sys
import threading
from ctypes import wintypes as W
from pathlib import Path

BASE = Path(__file__).resolve().parent
EXE = BASE / "bin" / "ipatool-2.8.3-windows-amd64.exe"
EXPECTED = "a6d41d1b53748af71bb31743d2c70ff06cdbf582a99ef2131fa8e5958162a864"
K = C.WinDLL("kernel32", use_last_error=True)
K.WriteConsoleInputW.argtypes = [W.HANDLE, C.c_void_p, W.DWORD, C.POINTER(W.DWORD)]
K.WriteConsoleInputW.restype = W.BOOL
K.GetConsoleProcessList.argtypes = [C.POINTER(W.DWORD), W.DWORD]
K.GetConsoleProcessList.restype = W.DWORD


class Key(C.Structure):
    _fields_ = [
        ("event", W.WORD),
        ("down", W.BOOL),
        ("repeat", W.WORD),
        ("vk", W.WORD),
        ("scan", W.WORD),
        ("char", W.WORD),
        ("state", W.DWORD),
    ]


def supply(handle, secret):
    units = bytearray((secret + "\r").encode("utf-16-le"))
    keys = (Key * (len(units) // 2))()
    try:
        for i, key in enumerate(keys):
            key.event = key.down = key.repeat = 1
            key.char = units[2 * i] | units[2 * i + 1] << 8
            if key.char == 13:
                key.vk = 13
        n = W.DWORD()
        if not K.WriteConsoleInputW(handle, keys, len(keys), C.byref(n)) or n.value != len(keys):
            raise OSError("console input unavailable")
    finally:
        C.memset(C.addressof(keys), 0, C.sizeof(keys))
        units[:] = b"\0" * len(units)


def relay(command, secret, timeout):
    # Never use a shared or visible terminal. Only our child owns the input stream.
    owners = (W.DWORD * 4)()
    if K.GetConsoleWindow() or K.GetConsoleProcessList(owners, 4) != 1 or owners[0] != os.getpid():
        return 90
    with open("CONIN$", "rb", buffering=0) as terminal:
        handle = msvcrt.get_osfhandle(terminal.fileno())
        proc = subprocess.Popen(
            command,
            cwd=BASE,
            stdin=terminal,
            stdout=sys.stdout.buffer,
            stderr=subprocess.PIPE,
            bufsize=0,
        )

        def prompt():
            tail = b""
            count = 0
            while True:
                data = proc.stderr.read(2048)
                if not data:
                    return
                tail = (tail + data)[-2048:]
                if b"enter passphrase to unlock " in tail and b"Apple ID password): " in tail:
                    count += 1
                    if count > 6:
                        proc.kill()
                        return
                    try:
                        supply(handle, secret)
                    except (
                        OSError,
                        ValueError,
                        TypeError,
                        OverflowError,
                        subprocess.SubprocessError,
                    ):
                        proc.kill()
                        return
                    tail = b""

        reader = threading.Thread(target=prompt, daemon=True)
        reader.start()
        try:
            return proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            return 91
        finally:
            reader.join(timeout=1)
            proc.stderr.close()


def main():
    args = sys.argv[2:]
    if not args or not (
        args[0] in ("search", "list-versions", "get-version-metadata", "download")
        or args in (["auth", "info"], ["auth", "revoke"])
    ):
        return 90
    if hashlib.sha256(EXE.read_bytes()).hexdigest() != EXPECTED:
        return 90
    secret = sys.stdin.buffer.read().decode("utf-8")
    if any(c in secret for c in "\x00\r\n"):
        return 90
    return relay([str(EXE), *args, "--format", "json"], secret, int(sys.argv[1]))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, OverflowError, subprocess.SubprocessError):
        sys.exit(90)
