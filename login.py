"""Launch the original interactive CLI with the user's console as its terminal."""

import ctypes
import subprocess
import sys
from pathlib import Path

ctypes.windll.kernel32.SetConsoleTitleW("IPA 助手  |  ipatool 登录")
print(
    """
  登录 App Store   /   ipatool 2.8.3
  ────────────────────────────────────────────
  请直接在下面的英文提示后输入，每一步按回车确认。

  enter Apple ID    Apple 账户邮箱或手机号
  enter password    Apple 账户密码，输入时会隐藏内容
  enter 2FA code    如有提示，输入受信任设备收到的六位验证码
  enter passphrase  本地口令。首次自行设置，以后输入同一个口令

  下方由第三方开源工具 ipatool 直接处理登录，并在本机保存凭据。
  请勿把密码、验证码或此窗口截图发给别人。按 Ctrl+C 可取消。
""",
    flush=True,
)
exe = Path(__file__).resolve().parent / "bin" / "ipatool-2.8.3-windows-amd64.exe"
try:
    rc = subprocess.call([str(exe), "auth", "login"])
    if rc:
        input("\n登录没有完成。请查看上方提示，按回车返回助手。")
    else:
        input("\n登录完成。按回车返回助手，然后用刚才的本地口令解锁。")
    sys.exit(rc)
except (KeyboardInterrupt, EOFError):
    sys.exit(1)
