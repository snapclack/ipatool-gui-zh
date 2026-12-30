"""Shared Windows language selection and sign-in instructions."""

import ctypes
import os
from pathlib import Path

CONFIG = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "IPAHelper" / "language.txt"
CHOICES = ("auto", "zh", "en")


def resolve(mode="auto", ui_id=None):
    if mode in ("zh", "en"):
        return mode
    if ui_id is None:
        ui_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    return "zh" if (ui_id & 0x3FF) == 0x04 else "en"


def preference():
    try:
        value = CONFIG.read_text("ascii").strip()
        if value in CHOICES:
            return value
    except (OSError, UnicodeError):
        pass
    return "auto"


def save(mode):
    if mode not in CHOICES:
        raise ValueError("Unknown language")
    CONFIG.parent.mkdir(exist_ok=True, parents=True)
    CONFIG.write_text(mode, encoding="ascii")


def steps(lang):
    if lang == "zh":
        return [
            (
                "enter Apple ID",
                "Apple 账户",
                "输入你在 App Store 使用的邮箱或手机号，按回车。请确认这个账户已在手机上使用过 App Store。",
            ),
            (
                "enter password",
                "Apple 账户密码",
                "输入刚才那个 Apple 账户的密码。屏幕会隐藏输入内容，输完按回车。首次准备登录可能要等几分钟。",
            ),
            (
                "enter 2FA code",
                "六位验证码 · 仅在提示时输入",
                "仅在你本人发起登录时，在受信任设备上点「允许」。输入收到的六位数字后按回车，不要把验证码加在密码后面。",
            ),
            (
                "enter passphrase",
                "本地口令 · 首次自己设置",
                "即使提示写着 unlock，第一次也要自己创建一个独立的强口令并记好。以后输入同一个口令。不要填 Apple 密码、Windows 密码或验证码。",
            ),
            (
                "Unlock",
                "返回助手解锁",
                "看到登录完成后按回车。回到助手，点「解锁」并再次输入第 4 步的本地口令。已显示「待解锁」时可直接做这一步。",
            ),
        ]
    return [
        (
            "enter Apple ID",
            "Apple Account",
            "Enter the email or phone number you use for the App Store, then press Enter. Set up the account in the App Store on your device first.",
        ),
        (
            "enter password",
            "Apple Account password",
            "Enter the password for that Apple Account. The input is masked. Press Enter and allow a few minutes for the first sign-in.",
        ),
        (
            "enter 2FA code",
            "Six-digit code · only if prompted",
            "Approve only a sign-in you started. Enter the six digits from your trusted device and press Enter. Do not append the code to your password.",
        ),
        (
            "enter passphrase",
            "Local passphrase · create it the first time",
            "Even if the prompt says unlock, first choose a new, strong local passphrase and save it. Reuse it next time. Do not enter your Apple or Windows password or a verification code.",
        ),
        (
            "Unlock",
            "Return to IPA Helper",
            "After sign-in, press Enter. Click Unlock in the app and enter the local passphrase from step 4 again. If your account is already saved and locked, start here.",
        ),
    ]


def tip(lang):
    return (
        "具体顺序以窗口提示为准。凭据由 ipatool 保存在本机。不要分享登录窗口截图、密码、验证码或本地口令。"
        if lang == "zh"
        else "Follow the actual prompts, which may appear in a different order. ipatool stores credentials locally. Never share the sign-in window, passwords, codes or passphrase."
    )
