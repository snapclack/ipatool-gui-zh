"""Fetch only the pinned upstream binary, verify both hashes and start the GUI."""

import hashlib
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
NAME = "ipatool-2.8.3-windows-amd64"
ARCHIVE = NAME + ".tar.gz"
URL = "https://github.com/majd/ipatool/releases/download/v2.8.3/" + ARCHIVE
MEMBER = "bin/" + NAME + ".exe"
ARCHIVE_SHA = "1f702d7ae7c38466406527e2fa242c67d8dcbc643ff4c3e4103d783c92faa46b"
BINARY_SHA = "a6d41d1b53748af71bb31743d2c70ff06cdbf582a99ef2131fa8e5958162a864"


def digest(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def install(base):
    target = base / MEMBER
    if target.exists():
        if digest(target) != BINARY_SHA:
            raise ValueError("已有程序校验失败。请保留原文件并解压到全新目录。")
        return target
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        src = base / ARCHIVE
        if not src.exists():
            src = Path(tmp) / ARCHIVE
            print("正在从 ipatool 官方 GitHub 下载 Windows x64 版，约 26 MB…", flush=True)
            with urllib.request.urlopen(URL, timeout=60) as response, src.open("xb") as out:
                if not response.geturl().startswith("https://"):
                    raise ValueError("下载地址必须使用 HTTPS。")
                while chunk := response.read(1024 * 1024):
                    if out.tell() + len(chunk) > 32 * 1024 * 1024:
                        raise ValueError("压缩包大小异常。")
                    out.write(chunk)
        if digest(src) != ARCHIVE_SHA:
            raise ValueError("压缩包校验失败，已停止。")
        stage = Path(tmp) / "ipatool.exe"
        with tarfile.open(src, "r:gz") as tar:
            info = tar.getmember(MEMBER)
            if not info.isfile() or info.size > 80 * 1024 * 1024:
                raise ValueError("压缩包内容异常。")
            with tar.extractfile(info) as binary, stage.open("xb") as out:
                shutil.copyfileobj(binary, out)
        if digest(stage) != BINARY_SHA:
            raise ValueError("程序文件校验失败，已停止。")
        stage.rename(target)
    return target


def main():
    if (
        sys.platform != "win32"
        or platform.machine().lower() not in ("amd64", "x86_64")
        or sys.version_info < (3, 10)
    ):
        raise RuntimeError("本版需要 Windows x64 和 Python 3.10 或以上版本。")
    import tkinter

    pyw = Path(sys.executable).with_name("pythonw.exe")
    if not pyw.is_file() or tkinter.TkVersion < 8.6:
        raise RuntimeError("请使用包含 tkinter 和 pythonw.exe 的标准 Python 安装。")
    install(BASE)
    subprocess.Popen([str(pyw), "-I", "-B", "-X", "utf8", str(BASE / "assistant.pyw")], cwd=BASE)


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, ValueError, KeyError, RuntimeError, tarfile.TarError) as error:
        print("启动失败：", error)
        print("如下载受限，请手动下载以下文件放在 start.cmd 旁，再次启动。")
        print(URL)
        sys.exit(1)
