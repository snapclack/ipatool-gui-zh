"""Keep Apple sign-in in the upstream terminal. Never capture password or 2FA."""

import ctypes
import hashlib
import subprocess
import sys
import textwrap
from pathlib import Path

BASE = Path(__file__).resolve().parent
if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(BASE))
import guide
from session import EXE, EXPECTED


def sign_in(language):
    lang = guide.resolve(language)
    zh = lang == "zh"
    ctypes.windll.kernel32.SetConsoleTitleW("IPA 助手  |  登录" if zh else "IPA Helper  |  Sign in")
    print(
        "\n  " + ("登录 App Store" if zh else "Sign in to the App Store") + "   /   ipatool 2.8.3"
    )
    print(
        "  "
        + (
            "找到对应的英文提示后输入，每步按回车。按 Ctrl+C 取消。"
            if zh
            else "Match the prompt below. Press Enter after each step, or Ctrl+C to cancel."
        )
    )
    for i, (prompt, title, body) in enumerate(guide.steps(lang), 1):
        print(f"\n  {i}. {prompt}  |  {title}")
        print(
            textwrap.fill(
                body, width=37 if zh else 74, initial_indent="     ", subsequent_indent="     "
            )
        )
    print(
        "\n"
        + textwrap.fill(
            guide.tip(lang), width=38 if zh else 76, initial_indent="  ", subsequent_indent="  "
        )
    )
    print("  " + "-" * 68, flush=True)
    if not EXE.is_file() or hashlib.sha256(EXE.read_bytes()).hexdigest() != EXPECTED:
        input(
            "ipatool 校验失败，请按回车返回。"
            if zh
            else "ipatool verification failed. Press Enter to return."
        )
        return 1
    try:
        rc = subprocess.call([str(EXE), "auth", "login"])
        if rc:
            input(
                "\n登录未完成。请查看上方提示，按回车返回助手。"
                if zh
                else "\nSign-in failed. Check the message above. Press Enter to return."
            )
        else:
            input(
                "\n登录完成。按回车返回助手，再用本地口令解锁。"
                if zh
                else "\nSigned in. Press Enter to return, then unlock with your local passphrase."
            )
        return rc
    except (KeyboardInterrupt, EOFError):
        return 1


if __name__ == "__main__":
    sys.exit(sign_in(sys.argv[1] if len(sys.argv) > 1 else guide.preference()))
