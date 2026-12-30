import ctypes
import hashlib
import json
import os
import plistlib
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
import uuid
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from zipfile import ZipFile

BASE = Path(__file__).resolve().parent
FROZEN = getattr(sys, "frozen", False)
if not FROZEN:
    sys.path.insert(0, str(BASE))
import guide

MODE = guide.preference()
LANG = guide.resolve(MODE)


def tr(zh, en):
    return zh if LANG == "zh" else en


def companion(login=False):
    if FROZEN:
        return [str(BASE / "IPAConsole.exe")] + (["--login", LANG] if login else [])
    return [str(PY), "-I", "-B", str(BASE / ("login.py" if login else "session.py"))] + (
        [LANG] if login else []
    )


def resources():
    return [
        (
            "App Weight Watch",
            tr(
                "对比已收录版本的大小、变化幅度、发布日期和最低 iOS。历史记录从网站开始追踪时算起。",
                "Compare sizes, changes, release dates and minimum iOS. History starts when tracking begins.",
            ),
        ),
        (
            tr("七麦数据", "Qimai"),
            tr(
                "查看更新日志、版本对比和发版频率。可按商店地区查询，部分内容可能要求登录。",
                "Compare release notes and update frequency by region. Some data may require a site account.",
            ),
        ),
        (
            "Apple App Store",
            tr(
                "核对官方版本号、更新内容、系统要求和当前大小。详情页通常没有每个旧版本的大小。",
                "Check official release notes, dates, system requirements and current size. Older sizes are usually unavailable.",
            ),
        ),
        (
            "iPa4Fun",
            tr(
                "补查旧版本和英文更新说明。页面上的大小可能对应最新版，请核对版本号。",
                "Look up archived versions and English release notes. A listed size may refer to the latest release.",
            ),
        ),
        (
            tr("iPA 应用商店 · DumpIPA", "DumpIPA"),
            tr(
                "参考外部版本 ID 和部分包体积。第三方处理过的包大小可能与官方 IPA 不同，日期请以 Apple 为准。",
                "Check external version IDs and some package sizes. Third-party packages may differ. Confirm dates with Apple.",
            ),
        ),
    ]


def resource_url(index, aid, region):
    country = region.lower()
    if not re.fullmatch("[a-z]{2}", country):
        country = "us"
    app = aid if re.fullmatch("[0-9]{1,18}", str(aid)) else ""
    return [
        "https://www.appweight.watch/",
        "https://www.qimai.cn/" + (f"app/version/appid/{app}/country/{country}" if app else ""),
        f"https://apps.apple.com/{country}/" + (f"app/id{app}" if app else ""),
        "https://www.ipa4fun.com/",
        "https://www.dumpipa.com/",
    ][index]


EXE = BASE / "bin" / "ipatool-2.8.3-windows-amd64.exe"
EXPECTED = "a6d41d1b53748af71bb31743d2c70ff06cdbf582a99ef2131fa8e5958162a864"
PY = Path(sys.executable).with_name("python.exe")
DEFAULT = Path.home() / "Downloads" / "IPA"
OLD = Path.home() / "Music" / "iTunes" / "iTunes Media" / "Mobile Applications"
BLUE = "#1758c6"
INK = "#132849"
MUTED = "#50647c"
BG = "#f1f5fa"
FONT = "Microsoft YaHei UI"
_phrase = None


class Locked(RuntimeError):
    pass


class Missing(RuntimeError):
    pass


def event(action, result):
    # Log only fixed event codes. No command arguments, profile data or raw output.
    try:
        folder = Path(os.environ["LOCALAPPDATA"]) / "IPAHelper"
        folder.mkdir(exist_ok=True)
        log = folder / "status.log"
        with log.open("a", encoding="utf-8") as stream:
            stream.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {action} {result}\n")
    except OSError:
        pass


def verify():
    if not EXE.is_file() or hashlib.sha256(EXE.read_bytes()).hexdigest() != EXPECTED:
        raise RuntimeError(
            tr(
                "未找到已校验的 ipatool 2.8.3，或程序文件已改变。",
                "ipatool 2.8.3 is missing or has changed. Please restore the verified binary.",
            )
        )


def explain(s):
    t = s.lower()
    for keys, msg in [
        (
            [
                "keyring",
                "failed to get account",
                "not logged in",
                "run 'ipatool auth login",
                "not provisioned",
                "expired",
                "invalid credentials",
                "authentication required",
            ],
            tr(
                "没有可用的登录凭据。请先点右上角「登录 Apple 账户」。",
                "No usable session. Sign in to your Apple Account.",
            ),
        ),
        (
            ["license", "not purchased", "not entitled", "not owned"],
            tr(
                "此账户没有该应用的授权。请先在 iPhone 上用同一账户获取应用，再试一次。",
                "Get this app on your iPhone with the same Apple Account first, then try again.",
            ),
        ),
        (
            ["403", "forbidden"],
            tr(
                "Apple 拒绝了请求（403）。请稍后重试，避免连续登录。",
                "Apple denied the request (403). Wait before signing in again.",
            ),
        ),
        (
            ["502", "503", "504", "bad gateway"],
            tr(
                "Apple 服务暂时不可用，请稍后重试。",
                "Apple services are temporarily unavailable. Try later.",
            ),
        ),
        (
            ["429", "too many"],
            tr("请求过于频繁，请稍后再试。", "Too many requests. Please wait before retrying."),
        ),
        (
            ["not found", "not available"],
            tr(
                "没有找到该应用或版本，请确认商店地区、设备类型和应用授权。",
                "App or version unavailable. Check your region, device and purchase history.",
            ),
        ),
        (
            ["timeout", "connection", "network", "certificate"],
            tr(
                "连接 Apple 服务失败，请检查网络后重试。",
                "Could not reach Apple. Check your connection and try again.",
            ),
        ),
        (
            ["space", "disk full"],
            tr("保存位置的剩余空间不足。", "Not enough free space in the destination folder."),
        ),
    ]:
        if any(k in t for k in keys):
            return msg
    code = re.search(r"\b[45]\d\d\b", s)
    return tr(
        "操作未完成。请确认账户授权、网络及版本是否仍可用。",
        "Check your account, network and version availability.",
    ) + (" HTTP " + code[0] if code else "")


def parse(data, rc):
    records = []
    for line in data.decode("utf-8", "replace").splitlines():
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                records.append(obj)
        except ValueError:
            pass
    good = next(
        (
            r
            for r in reversed(records)
            if "apps" in r
            or r.get("success") is True
            or "externalVersionIdentifiers" in r
            or "displayVersion" in r
        ),
        None,
    )
    if rc or good is None:
        error = next((str(r["error"]) for r in reversed(records) if r.get("error")), "")
        low = error.lower()
        if "keychain passphrase is required" in low:
            raise Locked(
                tr(
                    "已保存账户，点击「解锁」输入 ipatool 本地口令。",
                    "Account saved. Click Unlock and enter your local ipatool passphrase.",
                )
            )
        if "could not be found in the keyring" in low or "item not found in keyring" in low:
            raise Missing(
                tr(
                    "未找到本机登录凭据，请先登录 Apple 账户。",
                    "No saved credentials. Sign in to your Apple Account.",
                )
            )
        if any(
            k in low
            for k in (
                "decrypt",
                "cipher:",
                "go-jose",
                "authentication tag",
                "incorrect passphrase",
                "invalid passphrase",
                "failed to get item",
            )
        ):
            raise Locked(
                tr(
                    "本地凭据解锁失败，请确认输入的是之前设置的本地口令。",
                    "Unlock failed. Check the local passphrase you set during first sign-in.",
                )
            )
        if "failed to configure terminal" in low:
            raise RuntimeError(
                tr(
                    "解锁窗口初始化失败，请关闭助手后重新打开。",
                    "Could not initialize the unlock console. Restart IPA Helper.",
                )
            )
        raise RuntimeError(explain(error))
    return good


def run(*args, timeout=80):
    verify()
    action = "auth-" + args[1] if args[0] == "auth" else args[0]
    secret = _phrase
    try:
        if secret is None:
            p = subprocess.run(
                [str(EXE), *args, "--format", "json", "--non-interactive"],
                check=False,
                cwd=BASE,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=timeout,
            )
        else:
            p = subprocess.run(
                [*companion(), str(timeout), *args],
                check=False,
                cwd=BASE,
                input=secret.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=timeout + 10,
            )
            if p.returncode == 90:
                raise RuntimeError(
                    tr(
                        "无法初始化安全输入通道，请重新启动助手。",
                        "Could not open a private input channel. Restart IPA Helper.",
                    )
                )
            if p.returncode == 91:
                raise RuntimeError(
                    tr(
                        "操作超时，请检查网络后再试。",
                        "Request timed out. Check your connection and retry.",
                    )
                )
        data = parse(p.stdout, p.returncode)
        event(action, "ok")
        if action == "auth-info":
            return {"success": True}
        return data
    except subprocess.TimeoutExpired:
        event(action, "timeout")
        raise RuntimeError(
            tr("等待超时，请检查网络后重试。", "Timed out. Check your connection and retry.")
        )
    except RuntimeError as ex:
        event(action, type(ex).__name__)
        raise


def ipa_info(file):
    with ZipFile(file) as z:
        e = next(
            x for x in z.infolist() if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", x.filename)
        )
        if e.file_size > 8 * 1024 * 1024:
            raise ValueError()
        p = plistlib.loads(z.read(e))
    return (
        str(p.get("CFBundleDisplayName") or p.get("CFBundleName") or file.stem),
        str(p.get("CFBundleShortVersionString") or "—"),
        str(p.get("MinimumOSVersion") or "—"),
        str(p.get("CFBundleIdentifier") or ""),
    )


def inventory(folder):
    files = {}
    for place in dict.fromkeys([OLD, Path.home() / "Downloads", DEFAULT, folder]):
        for f in place.glob("*.ipa"):
            if f.name.startswith(".ipa-") or not f.is_file():
                continue
            try:
                files[f] = ipa_info(f)
            except Exception:  # noqa: BLE001 - isolate unreadable packages and UI data
                files[f] = (f.stem, tr("未知", "Unknown"), "—", "")
    return sorted(files.items(), key=lambda r: (r[1][0].casefold(), r[1][1]))


def download(folder, app, vid, platform, onfile):
    folder.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^\w.\- ()\u4e00-\u9fff]", "_", app["name"])[:55].strip(" .") or "App"
    temp = folder / (".ipa-" + uuid.uuid4().hex + ".ipa")
    args = ["download", *app["target"], "--platform", platform, "--output", str(temp)]
    if vid:
        args += ["--external-version-id", vid]
    onfile(temp)
    try:
        run(*args, timeout=5400)
        try:
            _name, ver, _, bid = ipa_info(temp)
        except Exception:  # noqa: BLE001 - isolate unreadable packages and UI data
            raise RuntimeError(
                tr(
                    "下载结果无法识别为完整的 IPA，请重试。",
                    "The download is not a readable IPA. Try again.",
                )
            )
        if app.get("bundleID") and bid.lower() != app["bundleID"].lower():
            raise RuntimeError(
                tr(
                    "包内应用标识与选择不符，已停止保存。",
                    "The downloaded bundle ID does not match the selected app. File not saved.",
                )
            )
        ver = re.sub(r"[^a-zA-Z0-9_.-]", "_", ver)[:40]
        base = f"{stem} {ver}" + (f" ({vid})" if vid else "")
        for i in range(10000):
            dest = folder / (base + ("" if not i else f" ({i})") + ".ipa")
            try:
                temp.rename(dest)  # On Windows this never replaces an existing file.
                return dest
            except FileExistsError:
                continue
        raise RuntimeError(
            tr(
                "同名文件过多，请更换目录。",
                "Too many files with the same name. Choose another folder.",
            )
        )
    finally:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass


class Assistant:
    def __init__(self, root):
        self.root = root
        self.last_file = None
        self.mode = "missing"
        self.locked = False
        root.configure(bg=BG)
        w, h = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(
            f"{min(1020, w - 48)}x{min(700, h - 96)}+{max(8, (w - 1020) // 2)}+{max(8, (h - 700) // 2 - 16)}"
        )
        root.minsize(820, 560)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.option_add("*Font", (FONT, 10))
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", font=(FONT, 10))
        style.configure(
            "Treeview",
            rowheight=31,
            fieldbackground="white",
            background="white",
            foreground=INK,
            borderwidth=0,
        )
        style.map(
            "Treeview", background=[("selected", "#d9e9ff")], foreground=[("selected", "#103f91")]
        )
        style.configure(
            "Treeview.Heading",
            background="#e8eff8",
            foreground=MUTED,
            relief="flat",
            padding=(6, 7),
            font=(FONT, 9, "bold"),
        )
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(19, 8), foreground=MUTED, background=BG)
        style.map(
            "TNotebook.Tab", foreground=[("selected", BLUE)], background=[("selected", "white")]
        )
        self.jobs = queue.Queue()
        self.busy = False
        self.actions = []
        self.apps = {}
        self.chosen = None
        self.local = []
        self.details = {}
        self.folder = DEFAULT
        self.temp = None
        self.logged = False
        self.stop = threading.Event()
        self.build()
        self.root.after(80, self.pump)
        self.lock(True)
        self.root.after(120, self.check)

    def build(self):
        root = self.root
        root.title(tr("IPA 助手", "IPA Helper") + "  1.1  ·  ipatool 2.8.3")
        top = tk.Frame(root, bg=INK, padx=21, pady=12)
        top.pack(fill="x")
        tk.Label(
            top, text=tr("IPA 助手", "IPA Helper"), font=(FONT, 16, "bold"), bg=INK, fg="white"
        ).pack(side="left")
        self.language = ttk.Combobox(
            top,
            state="readonly",
            values=(tr("跟随系统", "System"), "简体中文", "English"),
            width=10,
        )
        self.language.current(guide.CHOICES.index(MODE))
        self.language.pack(side="left", padx=(16, 0), ipady=2)
        self.language.bind("<<ComboboxSelected>>", self.change_language)
        self.primary = self.btn(top, tr("登录 Apple 账户", "Sign in to Apple"), self.login, True)
        self.primary.pack(side="right")
        self.logout = self.btn(top, tr("退出登录", "Sign out"), self.revoke)
        self.logout.pack(side="right", padx=(0, 8))
        self.account = tk.Label(top, text=tr("正在检查…", "Checking…"), bg=INK, fg="#cddbf0")
        self.account.pack(side="right", padx=13)
        bottom = tk.Frame(root, bg=BG, padx=18, pady=9)
        bottom.pack(side="bottom", fill="x")
        self.btn(bottom, tr("打开下载目录", "Open folder"), self.open_dir, lock=False).pack(
            side="right"
        )
        self.btn(bottom, tr("更改目录", "Change folder"), self.change_dir).pack(
            side="right", padx=7
        )
        self.path = tk.Label(bottom, text=str(self.folder), bg=BG, fg=MUTED, anchor="w")
        self.path.pack(side="left", fill="x", expand=True)
        self.saved_bar = tk.Frame(root, bg="#ddf6e9", padx=15, pady=5)
        self.btn(self.saved_bar, "×", self.dismiss_success, lock=False).pack(
            side="right", padx=(6, 0)
        )
        self.btn(self.saved_bar, tr("定位文件", "Show file"), self.locate_saved, lock=False).pack(
            side="right"
        )
        self.saved_label = tk.Label(
            self.saved_bar,
            anchor="w",
            bg="#ddf6e9",
            fg="#08623e",
            font=(FONT, 10, "bold"),
            justify="left",
        )
        self.saved_label.pack(side="left", fill="x", expand=True)
        self.saved_label.bind(
            "<Configure>", lambda e: self.saved_label.configure(wraplength=max(220, e.width - 10))
        )
        footer = tk.Frame(root, bg="#e4edfc", padx=15, pady=8)
        footer.pack(side="bottom", fill="x")
        self.cancel = self.btn(footer, tr("停止查询", "Stop lookup"), self.stop.set, lock=False)
        self.status = tk.Label(
            footer,
            bg="#e4edfc",
            fg="#173e77",
            anchor="w",
            justify="left",
            wraplength=740,
            text=tr("正在检查本地登录状态…", "Checking local sign-in status…"),
        )
        self.status.pack(fill="x", expand=True, side="left")
        self.status.bind(
            "<Configure>", lambda e: self.status.configure(wraplength=max(230, e.width - 8))
        )
        self.nb = ttk.Notebook(root)
        self.nb.pack(fill="both", expand=True, padx=17, pady=(9, 0))
        store = tk.Frame(self.nb, bg="white", padx=15, pady=12)
        lib = tk.Frame(self.nb, bg="white", padx=15, pady=12)
        self.nb.add(store, text=tr("商店下载", "App Store"))
        self.nb.add(lib, text=tr("本机 IPA", "Local IPAs"))
        self.nb.bind("<<NotebookTabChanged>>", self.tab)
        row = self.row(store)
        self.q = ttk.Entry(row, font=(FONT, 11))
        self.q.pack(side="left", fill="x", expand=True, ipady=5)
        self.q.bind("<Return>", lambda e: self.search())
        self.platform = ttk.Combobox(row, values=["iPhone", "iPad"], state="readonly", width=9)
        self.platform.current(0)
        self.platform.pack(side="left", padx=9, ipady=4)
        self.platform.bind("<<ComboboxSelected>>", lambda e: self.setapps([]))
        self.btn(row, tr("搜索应用", "Search"), self.search, True).pack(side="left")
        self.note(
            store,
            tr(
                "输入应用名称、App Store 链接或数字 ID。选择应用后，点击「查看历史版本」。",
                "Search by app name or paste an App Store link or numeric ID. Select an app to see its versions.",
            ),
        )
        panel = self.row(store, True)
        panel.columnconfigure((0, 1), weight=1, uniform="cols")
        panel.rowconfigure(0, weight=1)
        left = tk.Frame(panel, bg="white")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 9))
        right = tk.Frame(panel, bg="white")
        right.grid(row=0, column=1, sticky="nsew", padx=(9, 0))
        self.title(left, tr("1    选择应用", "1    Choose an app"))
        self.title(right, tr("2    选择版本", "2    Choose a version"))
        lbar = self.row(left, side="bottom", pad=(10, 0))
        self.btn(lbar, tr("查看历史版本", "Version history"), self.versions, True).pack(side="left")
        self.btn(lbar, tr("下载最新版", "Get latest"), self.latest).pack(side="left", padx=7)
        rbar = self.row(right, side="bottom", pad=(10, 0))
        self.btn(rbar, tr("下载所选版本", "Download selected"), self.selected_download, True).pack(
            side="right"
        )
        self.btn(rbar, tr("查询更多版本号", "Load more"), self.more).pack(side="left")
        self.at = self.table(
            left,
            [
                (tr("应用", "App"), 140),
                (tr("版本", "Version"), 70),
                (tr("应用标识", "Bundle ID"), 150),
            ],
        )
        self.at.bind("<Double-1>", lambda e: self.versions())
        self.at.bind("<<TreeviewSelect>>", self.pick)
        self.vt = self.table(
            right,
            [
                (tr("版本号", "Version"), 100),
                (tr("发布日期", "Released"), 110),
                (tr("版本 ID ↓", "Version ID ↓"), 120),
            ],
        )
        self.vt.bind("<Double-1>", lambda e: self.one())
        self.note(
            store,
            tr(
                "历史版本按 ID 降序排列。双击某行可单独查版本号。只下载已授权的应用，不会自动购买或安装。",
                "Double-click a row to look up its version. Downloads require a license. No automatic purchases or installs.",
            ),
        )
        bar = self.row(lib)
        self.filter = tk.StringVar()
        self.filter.trace_add("write", lambda *_: self.render_local())
        ttk.Entry(bar, textvariable=self.filter).pack(side="left", fill="x", expand=True, ipady=5)
        self.btn(bar, tr("刷新清单", "Refresh"), self.refresh).pack(side="left", padx=8)
        self.btn(bar, tr("打开所在文件夹", "Show in folder"), self.reveal, lock=False).pack(
            side="left"
        )
        self.count = self.note(
            lib, tr("按应用名、版本号或文件名筛选。", "Filter by app, version or file name.")
        )
        self.lt = self.table(
            lib,
            [
                (tr("应用", "App"), 155),
                (tr("版本", "Version"), 90),
                (tr("最低 iOS", "Min. iOS"), 80),
                (tr("大小", "Size"), 100),
                (tr("文件名", "File name"), 330),
            ],
        )
        self.lt.bind("<Double-1>", lambda e: self.reveal())
        self.add_pages()

    def show_success(self, dest):
        self.last_file = dest
        try:
            size = f"   ·   {dest.stat().st_size / 1048576:.1f} MiB"
        except OSError:
            size = ""
        self.saved_label.configure(
            text=tr("下载并保存成功", "Downloaded and saved") + size + "    " + dest.name
        )
        self.saved_bar.pack(side="bottom", fill="x", before=self.status.master)

    def dismiss_success(self):
        self.last_file = None
        self.saved_bar.pack_forget()

    def locate_saved(self):
        if self.last_file and self.last_file.is_file():
            subprocess.Popen(["explorer.exe", "/select,", str(self.last_file)])
        else:
            self.dismiss_success()
            self.say(tr("文件已移动，请在本机 IPA 中刷新。", "File moved. Refresh Local IPAs."))

    def change_language(self, *_):
        global LANG, MODE
        if self.busy:
            return
        mode = guide.CHOICES[self.language.current()]
        try:
            guide.save(mode)
        except OSError:
            self.language.current(guide.CHOICES.index(MODE))
            self.say(tr("无法保存语言设置。", "Could not save language settings."))
            return
        MODE = mode
        if LANG == guide.resolve(mode):
            return
        lang = guide.resolve(mode)
        tab = self.nb.index("current")
        query, filterterm, device = self.q.get(), self.filter.get(), self.platform.current()
        versions = [(i, self.vt.item(i, "values")) for i in self.vt.get_children()]
        selection = self.vt.selection()
        apps = [(i, self.at.item(i, "values")) for i in self.at.get_children()]
        selected = self.at.selection()
        place = self.folder
        latest = self.last_file
        country = self.country.current()
        state = self.mode
        local = self.local
        scanned = hasattr(self, "scanned")
        LANG = lang
        for w in self.root.winfo_children():
            w.destroy()
        self.actions = []
        self.build()
        self.folder = place
        self.path.configure(text=str(place))
        self.platform.current(device)
        self.country.current(country)
        self.q.insert(0, query)
        for key, values in apps:
            self.at.insert("", "end", iid=key, values=values)
        if selected:
            self.at.selection_set(selected[0])
        for key, values in versions:
            text = values[0] if key in self.details else tr("双击查询", "Double-click")
            self.vt.insert("", "end", iid=key, values=(text, *values[1:]))
        if selection:
            self.vt.selection_set(selection[0])
            self.vt.see(selection[0])
        self.local = local
        if scanned:
            self.filter.set(filterterm)
        self.nb.select(tab)
        self.state(
            state,
            {
                "missing": tr("请先登录 Apple 账户。", "Sign in to your Apple Account."),
                "open": tr("已解锁，可以搜索应用。", "Unlocked. Search for an app."),
                "locked": tr(
                    "点击「解锁」输入首次设置的本地口令。",
                    "Click Unlock and enter your local passphrase.",
                ),
                "error": tr("请重新检查登录状态。", "Retry the sign-in check."),
            }[state],
        )
        if latest:
            self.show_success(latest)
        self.update_context()

    def info_page(self, parent):
        outer = tk.Frame(parent, bg="white")
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, bg="white", bd=0, highlightthickness=0)
        scroll = ttk.Scrollbar(outer, command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True, side="left")
        body = tk.Frame(canvas, bg="white")
        window = canvas.create_window(0, 0, window=body, anchor="nw")
        body.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        def resize(e):
            canvas.itemconfigure(window, width=e.width)
            for label, extra in body.wrapping:
                label.configure(wraplength=max(230, e.width - extra))

        body.wrapping = []
        canvas.bind("<Configure>", resize)

        def wheel(e):
            if canvas.winfo_ismapped() and canvas.yview() != (0.0, 1.0):
                canvas.yview_scroll(-int(e.delta / 120), "units")

        parent._wheel = wheel
        return body

    def info_row(self, body, num, title, desc, button=None, fn=None):
        line = tk.Frame(body, bg="white", pady=8)
        line.pack(fill="x", padx=(0, 9))
        tk.Label(
            line, text=f"{num:02}", bg="#edf4ff", fg=BLUE, pady=4, width=4, font=(FONT, 10, "bold")
        ).pack(side="left", anchor="n", padx=(0, 12))
        if button:
            self.btn(line, button, fn, lock=False).pack(side="right", padx=(12, 0))
        txt = tk.Frame(line, bg="white")
        txt.pack(side="left", fill="x", expand=True)
        tk.Label(txt, text=title, anchor="w", bg="white", fg=INK, font=(FONT, 10, "bold")).pack(
            fill="x"
        )
        label = tk.Label(
            txt,
            text=desc,
            bg="white",
            fg=MUTED,
            anchor="w",
            justify="left",
            font=(FONT, 9),
            wraplength=630,
        )
        label.pack(fill="x", pady=(2, 0))
        body.wrapping.append((label, 235 if button else 100))
        tk.Frame(body, bg="#e4ebf4", height=1).pack(fill="x", padx=(0, 12))

    def add_pages(self):
        self.refs = tk.Frame(self.nb, bg="white", padx=15, pady=12)
        self.help = tk.Frame(self.nb, bg="white", padx=15, pady=12)
        self.nb.add(self.refs, text=tr("文件信息查询", "App & file info"))
        self.nb.add(self.help, text=tr("登录指南", "Sign-in guide"))
        bar = self.row(self.refs)
        self.country = ttk.Combobox(
            bar,
            state="readonly",
            values=["CN", "US", "HK", "TW", "SG", "JP", "GB", "CA", "AU", "DE", "FR"],
            width=5,
        )
        self.country.current(0 if LANG == "zh" else 1)
        self.country.pack(side="right", ipady=2)
        tk.Label(bar, text=tr("商店地区", "Store region"), bg="white", fg=MUTED).pack(
            side="right", padx=8
        )
        self.context = tk.Label(bar, bg="white", fg=INK, font=(FONT, 11, "bold"), anchor="w")
        self.context.pack(fill="x", expand=True, side="left")
        self.update_context()
        self.note(
            self.refs,
            tr(
                "在商店页选中应用后，可直达 Apple 和七麦的详情页。其他网站可按应用名称搜索。",
                "Select an app in the store to open its Apple or Qimai page. Search by name on the other sites.",
            ),
        )
        warning = tk.Label(
            self.refs,
            bg="#fff6e5",
            fg="#86500e",
            anchor="w",
            justify="left",
            padx=10,
            pady=7,
            font=(FONT, 9),
            text=tr(
                "仅供查询。不要向第三方网站提交密码、验证码或 Cookie。商店显示大小、IPA 文件大小与安装占用可能不同。",
                "For reference only. Never enter passwords, codes or cookies on third-party sites. Store, IPA and installed sizes can differ.",
            ),
        )
        warning.pack(side="bottom", fill="x")
        warning.bind("<Configure>", lambda e: warning.configure(wraplength=max(200, e.width - 30)))
        panel = self.info_page(self.refs)
        for i, (name, desc) in enumerate(resources()):
            self.info_row(
                panel, i + 1, name, desc, tr("打开网站 ↗", "Open site ↗"), lambda i=i: self.visit(i)
            )
        self.title(self.help, tr("首次登录与本地解锁", "First sign-in and local unlock"))
        self.note(
            self.help,
            tr(
                "登录窗口由 ipatool 提供。按实际出现的英文提示逐项输入，每步按回车，按 Ctrl+C 取消。",
                "Match each English prompt in the ipatool window. Press Enter after each step or Ctrl+C to cancel.",
            ),
        )
        tip = tk.Label(
            self.help,
            text=guide.tip(LANG),
            anchor="w",
            justify="left",
            bg="#eef5ff",
            fg="#174879",
            padx=10,
            pady=7,
            font=(FONT, 9),
        )
        tip.pack(side="bottom", fill="x")
        tip.bind("<Configure>", lambda e: tip.configure(wraplength=max(200, e.width - 25)))
        helpbody = self.info_page(self.help)
        for i, (prompt, title, body) in enumerate(guide.steps(LANG)):
            self.info_row(helpbody, i + 1, title + "   /   " + prompt, body)

        def scroll(e):
            if self.nb.index("current") >= 2:
                self.root.nametowidget(self.nb.select())._wheel(e)

        self.root.bind("<MouseWheel>", scroll)

    def update_context(self):
        app = self.current()
        self.context.configure(
            text=(
                tr("推荐查询网站", "Recommended sites")
                if not app
                else f"{app['name'][:32]}   ·   ID {app['target'][1]}"
            )
        )

    def visit(self, index):
        app = self.current()
        url = resource_url(index, app["target"][1] if app else "", self.country.get())
        try:
            os.startfile(url)
        except OSError:
            self.say(
                tr(
                    "无法启动浏览器，请检查默认浏览器设置。",
                    "Cannot open this link. Check your default browser.",
                )
            )

    def row(self, parent, grow=False, side="top", pad=0):
        w = tk.Frame(parent, bg="white")
        w.pack(side=side, fill="both" if grow else "x", expand=grow, pady=pad)
        return w

    def title(self, p, t):
        tk.Label(p, text=t, bg="white", fg=INK, font=(FONT, 11, "bold")).pack(
            anchor="w", pady=(0, 8)
        )

    def note(self, p, t):
        x = tk.Label(p, text=t, bg="white", fg=MUTED, font=(FONT, 9), anchor="w")
        x.configure(justify="left", wraplength=730)
        x.bind("<Configure>", lambda e: x.configure(wraplength=max(220, e.width - 12)))
        x.pack(fill="x", pady=(8, 9))
        return x

    def btn(self, p, t, fn, main=False, lock=True):
        b = tk.Button(
            p,
            text=t,
            command=fn,
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=12,
            pady=6,
            cursor="hand2",
            bg=BLUE if main else "#eaf0fa",
            fg="white" if main else "#20467b",
            activebackground="#194b9e" if main else "#d9e6fa",
            activeforeground="white" if main else INK,
            disabledforeground="#a2b4cf" if main else "#899db8",
        )
        if lock:
            self.actions.append(b)
        return b

    def table(self, p, cols):
        box = tk.Frame(p, bg="#d9e2ef", padx=1, pady=1)
        box.pack(fill="both", expand=True)
        t = ttk.Treeview(
            box,
            show="headings",
            columns=[str(i) for i in range(len(cols))],
            height=4,
            selectmode="browse",
        )
        for i, (n, w) in enumerate(cols):
            t.heading(str(i), text=n, anchor="w")
            t.column(str(i), width=w, minwidth=45, anchor="w")
        sb = ttk.Scrollbar(box, command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        return t

    def say(self, s):
        self.status.configure(text=s)

    def lock(self, on):
        self.busy = on
        for b in self.actions:
            b.configure(state="disabled" if on else "normal")
        self.logout.configure(state="normal" if self.logged and not on else "disabled")
        self.language.configure(state="disabled" if on else "readonly")
        self.platform.configure(state="disabled" if on else "readonly")
        if not on:
            self.temp = None
            self.cancel.pack_forget()

    def task(self, msg, fn, done, cancel=False):
        if self.busy:
            return
        self.stop.clear()
        self.lock(True)
        self.say(msg)
        if cancel:
            self.cancel.pack(side="right")

        def work():
            try:
                self.jobs.put(("done", done, fn()))
            except Exception as ex:  # noqa: BLE001 - worker boundary, never log sensitive errors
                err = (
                    str(ex)
                    if isinstance(ex, RuntimeError)
                    else tr(
                        "任务未完成，请检查本机文件权限、可用空间和网络。",
                        "Check permissions, free disk space and your network connection.",
                    )
                )
                self.jobs.put(
                    (
                        "error",
                        self.on_locked
                        if isinstance(ex, Locked)
                        else self.on_missing
                        if isinstance(ex, Missing)
                        else self.say,
                        err,
                    )
                )

        threading.Thread(target=work, daemon=True).start()

    def pump(self):
        try:
            while True:
                kind, fn, value = self.jobs.get_nowait()
                if kind != "part":
                    self.lock(False)
                try:
                    fn(value)
                except Exception:  # noqa: BLE001 - isolate unreadable packages and UI data
                    self.say(
                        tr(
                            "返回的数据格式异常，请重新选择应用后再试。",
                            "Unexpected response. Select the app again and retry.",
                        )
                    )
                if (
                    kind != "part"
                    and not self.busy
                    and self.nb.index("current") == 1
                    and not hasattr(self, "scanned")
                ):
                    self.refresh()
        except queue.Empty:
            pass
        if self.temp and self.temp.exists():
            try:
                size = self.temp.stat().st_size / 1048576
                self.say(
                    tr(
                        f"下载中，已写入 {size:.1f} MiB，请保持窗口开启…",
                        f"Downloaded {size:.1f} MiB so far. Keep this window open…",
                    )
                )
            except OSError:
                pass
        self.root.after(125, self.pump)

    def state(self, mode, message):
        global _phrase
        self.mode = mode
        self.logged = mode == "open"
        self.locked = mode == "locked"
        if not self.logged:
            _phrase = None
        self.account.configure(
            text={
                "open": tr("已登录 · 已解锁", "Signed in · Unlocked"),
                "locked": tr("已保存账户 · 待解锁", "Saved · Locked"),
                "missing": tr("未登录", "Signed out"),
                "error": tr("检查失败", "Check failed"),
            }[mode]
        )
        self.primary.configure(
            text={
                "open": tr("锁定", "Lock"),
                "locked": tr("解锁", "Unlock"),
                "missing": tr("登录 Apple 账户", "Sign in to Apple"),
                "error": tr("重新检查", "Retry"),
            }[mode],
            command={
                "open": self.local_lock,
                "locked": self.unlock,
                "missing": self.login,
                "error": self.check,
            }[mode],
        )
        self.lock(False)
        self.say(message)

    def on_locked(self, msg):
        self.state("locked", msg)

    def on_missing(self, msg):
        self.state("missing", msg)

    def local_lock(self):
        self.on_locked(
            tr(
                "本次解锁已结束。再次使用商店时请点「解锁」，无需重新登录。",
                "Locked. To use the store again, click Unlock. No need to sign in again.",
            )
        )

    def unlock(self):
        global _phrase
        if self.busy:
            return
        value = simpledialog.askstring(
            tr("解锁已保存的账户", "Unlock saved account"),
            tr(
                "请输入首次登录时设置的 ipatool 本地口令（passphrase）。\n不要输入 Apple ID 密码或验证码。\n口令只在本次运行的内存中使用，点「锁定」或退出后清除。",
                "Enter the local ipatool passphrase you chose at first sign-in.\nDo not enter an Apple password or a verification code.\nIt stays in memory for this session until you lock or quit.",
            ),
            show="●",
            parent=self.root,
        )
        if value is None:
            return
        if not value and not messagebox.askyesno(
            tr("确认空口令", "Use a blank passphrase?"),
            tr(
                "仅当首次设置时直接按了回车，才使用空口令。要继续吗？",
                "Only continue if you originally pressed Enter without setting a passphrase. Continue?",
            ),
            parent=self.root,
        ):
            return
        _phrase = value
        self.check()

    def check(self, after_login=None):
        self.lock(False)

        def status():
            try:
                verify()
                run("auth", "info", timeout=15)
                return "open", tr(
                    "本机凭据可用。输入应用名称即可搜索，在线授权以商店返回为准。",
                    "Credentials unlocked. Search for an app to check store access.",
                )
            except Locked as e:
                return "locked", (
                    tr("登录成功。", "Signed in. ") if after_login == 0 else ""
                ) + str(e)
            except Missing as e:
                return "missing", str(e)
            except RuntimeError as e:
                return "error", str(e)

        def show(result):
            self.state(*result)
            if after_login == 0:
                self.nb.select(0)
            if after_login == 0 and self.locked:
                self.root.after(100, self.unlock)

        self.task(tr("正在检查本机凭据…", "Checking saved credentials…"), status, show)

    def login(self):
        self.nb.select(self.help)

        def interactive():
            verify()
            rc = subprocess.call(
                companion(login=True),
                cwd=BASE,
                creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
            event("login", "completed" if rc == 0 else "cancelled-or-failed")
            return rc

        self.task(
            tr(
                "请在新弹出的窗口登录。完成后按回车，返回这里解锁已保存的账户。",
                "Complete sign-in in the other window. Press Enter to return and unlock your saved account.",
            ),
            interactive,
            self.check,
        )

    def revoke(self):
        if messagebox.askyesno(
            tr("退出登录", "Sign out"),
            tr(
                "清除 ipatool 在这台电脑上的登录凭据？已下载的文件会保留。",
                "Remove ipatool credentials from this computer? Downloaded files will be kept.",
            ),
        ):
            self.task(
                tr("正在退出…", "Signing out…"),
                lambda: run("auth", "revoke"),
                lambda r: self.check(),
            )

    def require(self):
        if self.busy:
            return False
        if not self.logged:
            if self.locked:
                self.unlock()
            else:
                self.say(
                    tr(
                        "请先点击右上角的按钮检查或登录账户。",
                        "Use the account button at the top right to sign in or retry.",
                    )
                )
            return False
        return True

    def search(self):
        if not self.require():
            return
        term = self.q.get().strip()
        if not term or term.startswith("-"):
            return self.say(
                tr(
                    "请在搜索框里输入应用名或数字 ID。",
                    "Enter an app name or numeric ID in the search box.",
                )
            )
        m = re.fullmatch(
            r"(?:https://apps\.apple\.com/[^?\s]*?/)?(?:id)?([0-9]{5,18})(?:\?.*)?", term
        )
        if m:
            self.setapps([{"name": "App " + m[1], "id": m[1]}])
            return
        platform = self.platform.get().lower()
        self.setapps([])
        self.task(
            tr("正在搜索当前账户所在地区的 App Store…", "Searching your App Store region…"),
            lambda: run("search", term, "--platform", platform, "--limit", "20"),
            lambda r: self.setapps(r.get("apps") or []),
        )

    def setapps(self, rows):
        self.at.delete(*self.at.get_children())
        self.apps = {}
        self.clear_versions()
        for app in rows:
            aid = str(app.get("id") or app.get("trackId") or "")
            if not aid.isdigit():
                continue
            a = {
                "name": app.get("name") or app.get("trackName") or aid,
                "bundleID": app.get("bundleID") or app.get("bundleId") or "",
                "target": ["--app-id", aid],
            }
            key = self.at.insert(
                "", "end", values=(a["name"], app.get("version", "—"), a["bundleID"] or aid)
            )
            self.apps[key] = a
        if self.apps:
            self.at.selection_set(next(iter(self.apps)))
            self.say(
                tr(
                    f"已列出 {len(self.apps)} 个应用。双击应用查看历史版本。",
                    f"Results: {len(self.apps)}. Double-click an app for version history.",
                )
            )
        else:
            self.say(
                tr(
                    "暂无结果，请换个名称搜索，或直接输入 App Store 数字 ID。",
                    "No matches. Try another name or enter the numeric App Store ID.",
                )
            )

    def clear_versions(self):
        self.chosen = None
        self.details = {}
        self.vt.delete(*self.vt.get_children())

    def current(self):
        sel = self.at.selection()
        return self.apps.get(sel[0]) if sel else None

    def pick(self, *_):
        if self.current() != self.chosen:
            self.clear_versions()

    def versions(self):
        if not self.require():
            return
        a = self.current()
        if not a:
            return self.say(tr("请先搜索并选中应用。", "Search for and select an app first."))
        self.clear_versions()
        self.chosen = a
        plat = self.platform.get().lower()

        def show(r):
            if self.current() != a:
                return self.say(
                    tr(
                        "应用已切换，请重新查看历史版本。",
                        "Selection changed. Open version history again.",
                    )
                )
            ids = {
                str(x)
                for x in r.get("externalVersionIdentifiers", [])
                if re.fullmatch(r"[0-9]{1,19}", str(x))
            }
            for v in sorted(ids, key=int, reverse=True):
                self.vt.insert("", "end", iid=v, values=(tr("双击查询", "Double-click"), "—", v))
            if ids:
                self.vt.selection_set(str(max(ids, key=int)))
                self.more(5)
            else:
                self.say(
                    tr(
                        "Apple 未返回可下载的历史版本。",
                        "Apple returned no available historical versions.",
                    )
                )

        self.task(
            tr("正在获取版本列表…", "Loading version history…"),
            lambda: run("list-versions", *a["target"], "--platform", plat),
            show,
        )

    def more(self, n=10):
        self.fetch([i for i in self.vt.get_children() if i not in self.details][:n])

    def one(self):
        self.fetch(list(self.vt.selection()))

    def fetch(self, ids, then=None):
        if not self.require():
            return
        a = self.chosen
        if not a or a != self.current():
            return self.say(tr("请先点击「查看历史版本」。", "Select Version history first."))
        if not ids:
            return self.say(
                tr("没有更多待查版本。", "All available version numbers have been checked.")
            )
        platform = self.platform.get().lower()

        def update(item):
            if a != self.chosen:
                return
            v, ver, date = item
            self.details[v] = ver
            self.vt.item(v, values=(ver, date, v))
            self.say(
                tr(
                    f"共 {len(self.vt.get_children())} 个版本，已查询 {len(self.details)} 个版本号。",
                    f"Checked {len(self.details)} of {len(self.vt.get_children())} versions.",
                )
            )

        def work():
            for v in ids:
                if self.stop.is_set():
                    break
                r = run(
                    "get-version-metadata",
                    *a["target"],
                    "--external-version-id",
                    v,
                    "--platform",
                    platform,
                )
                self.jobs.put(
                    (
                        "part",
                        update,
                        (
                            v,
                            r.get("displayVersion") or tr("未知", "Unknown"),
                            str(r.get("releaseDate", ""))[:10] or "—",
                        ),
                    )
                )
                if len(ids) > 1:
                    self.stop.wait(0.35)

        def done(_):
            if a != self.chosen:
                return self.say(
                    tr(
                        "应用已切换，请重新查看历史版本。",
                        "Selection changed. Open version history again.",
                    )
                )
            self.say(
                tr(
                    f"共 {len(self.vt.get_children())} 个版本，已查询 {len(self.details)} 个版本号。可双击任意行查询。",
                    f"Checked {len(self.details)} of {len(self.vt.get_children())} versions. Double-click any row to check it.",
                )
            )
            if then and not self.stop.is_set():
                then()

        self.task(
            tr(
                f"共 {len(self.vt.get_children())} 个版本，正在逐个查询版本号…",
                f"Checking {len(self.vt.get_children())} versions one at a time…",
            ),
            work,
            done,
            True,
        )

    def selected_download(self):
        if not self.require():
            return
        sel = self.vt.selection()
        if not sel or not self.chosen or self.chosen != self.current():
            return self.say(tr("请先选择要下载的历史版本。", "Choose a version to download."))
        v = sel[0]
        if v not in self.details:
            return self.fetch([v], lambda: self.save(v))
        self.save(v)

    def latest(self):
        if self.require():
            self.save("")

    def save(self, v):
        a = self.current()
        if not a:
            return self.say(tr("请先选择应用。", "Select an app first."))
        label = (
            self.details.get(v, tr("未知", "Unknown")) + "  ·  ID " + v
            if v
            else tr("最新版", "Latest")
        )
        if not messagebox.askyesno(
            tr("确认下载", "Confirm download"),
            tr(
                f"{a['name']}   {label}\n\n保存到 {self.folder}\n\n仅下载到电脑，不会在设备上安装。",
                f"{a['name']}   {label}\n\nSave to {self.folder}\n\nThis only saves a file to your PC. It will not install the app.",
            ),
        ):
            return
        plat = self.platform.get().lower()
        self.dismiss_success()

        def done(dest):
            self.show_success(dest)
            self.say(
                tr(
                    "包内应用信息已核对。可点击「定位文件」查看保存位置。",
                    "Package details checked. Click Show file to open its location.",
                )
            )
            if hasattr(self, "scanned"):
                del self.scanned

        self.task(
            tr("正在请求下载，请保持窗口开启…", "Requesting download. Keep this window open…"),
            lambda: download(self.folder, a, v, plat, lambda f: setattr(self, "temp", f)),
            done,
        )

    def open_dir(self):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            os.startfile(self.folder)
        except OSError:
            self.say(
                tr(
                    "无法打开下载目录，请更改目录。",
                    "Cannot open the download folder. Choose another folder.",
                )
            )

    def change_dir(self):
        f = filedialog.askdirectory(
            title=tr("本次使用的 IPA 保存目录", "Choose a destination for this session"),
            initialdir=self.folder if self.folder.exists() else self.folder.parent,
        )
        if f:
            self.folder = Path(f)
            self.path.configure(text=str(self.folder))
            if hasattr(self, "scanned"):
                del self.scanned
            self.tab()

    def tab(self, *_):
        self.update_context()
        if self.nb.index("current") == 1 and not self.busy and not hasattr(self, "scanned"):
            self.refresh()

    def refresh(self):
        if self.busy:
            return
        self.scanned = True

        def done(rows):
            self.local = rows
            self.render_local()
            self.say(
                tr(
                    "只读取 IPA 包内信息，未上传文件。双击一行可打开文件所在位置。",
                    "Only local package details were read. Double-click a file to show it in Explorer.",
                )
            )

        self.task(
            tr("正在读取 iTunes 和下载目录中的 IPA…", "Reading local IPA files…"),
            lambda: inventory(self.folder),
            done,
        )

    def render_local(self):
        term = self.filter.get().strip().casefold()
        self.lt.delete(*self.lt.get_children())
        for i, (f, info) in enumerate(self.local):
            if term in " ".join([*info, f.name]).casefold():
                try:
                    size = f"{f.stat().st_size / 1048576:.1f} MiB"
                except OSError:
                    size = "—"
                self.lt.insert("", "end", iid=str(i), values=(*info[:3], size, f.name))
        self.count.configure(
            text=tr(
                f"显示 {len(self.lt.get_children())} / {len(self.local)} 个安装包    ·    可按名称、版本、应用标识或文件名筛选",
                f"Showing {len(self.lt.get_children())} of {len(self.local)} packages. Filter by name, version, bundle ID or file name.",
            )
        )

    def reveal(self):
        sel = self.lt.selection()
        if sel:
            file = self.local[int(sel[0])][0]
            if file.is_file():
                subprocess.Popen(["explorer.exe", "/select,", str(file)])
            else:
                self.say(tr("原文件已移动，请刷新清单。", "File moved. Refresh the list."))

    def close(self):
        if self.busy:
            self.stop.set()
            return self.say(
                tr(
                    "请先完成或关闭登录窗口，或等待当前操作结束再退出。",
                    "Finish sign-in or wait for the current task to end before closing.",
                )
            )
        self.root.destroy()


def main():
    ctypes.windll.user32.SetProcessDPIAware()
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\IPATool_GUI_ZH_283")
    if mutex and ctypes.windll.kernel32.GetLastError() == 183:
        messagebox.showinfo(
            tr("IPA 助手", "IPA Helper"),
            tr(
                "助手已经打开，请在任务栏切换到原窗口。",
                "IPA Helper is already running. Switch to it on the taskbar.",
            ),
        )
        return
    root = tk.Tk()
    if (BASE / "app.ico").is_file():
        root.iconbitmap(default=str(BASE / "app.ico"))
    Assistant(root)
    root.mainloop()


if __name__ == "__main__":
    main()
