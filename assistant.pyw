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
        raise RuntimeError("未找到已校验的 ipatool 2.8.3，或程序文件已改变。")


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
            "没有可用的登录凭据。请先点右上角「登录 Apple 账户」。",
        ),
        (
            ["license", "not purchased", "not entitled", "not owned"],
            "此账户没有该应用的授权。请先在 iPhone 上用同一账户获取应用，再试一次。",
        ),
        (["403", "forbidden"], "Apple 拒绝了请求（403）。请稍后重试，避免连续登录。"),
        (["502", "503", "504", "bad gateway"], "Apple 服务暂时不可用，请稍后重试。"),
        (["429", "too many"], "请求过于频繁，请稍后再试。"),
        (
            ["not found", "not available"],
            "没有找到该应用或版本，请确认商店地区、设备类型和应用授权。",
        ),
        (
            ["timeout", "connection", "network", "certificate"],
            "连接 Apple 服务失败，请检查网络后重试。",
        ),
        (["space", "disk full"], "保存位置的剩余空间不足。"),
    ]:
        if any(k in t for k in keys):
            return msg
    code = re.search(r"\b[45]\d\d\b", s)
    return "操作未完成。请确认账户授权、网络及版本是否仍可用。" + (
        " HTTP " + code[0] if code else ""
    )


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
            raise Locked("已保存账户，点击「解锁」输入 ipatool 本地口令。")
        if "could not be found in the keyring" in low or "item not found in keyring" in low:
            raise Missing("未找到本机登录凭据，请先登录 Apple 账户。")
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
            raise Locked("本地凭据解锁失败，请确认输入的是之前设置的本地口令。")
        if "failed to configure terminal" in low:
            raise RuntimeError("解锁窗口初始化失败，请关闭助手后重新打开。")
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
                [str(PY), "-I", "-B", str(BASE / "session.py"), str(timeout), *args],
                check=False,
                cwd=BASE,
                input=secret.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=timeout + 10,
            )
            if p.returncode == 90:
                raise RuntimeError("无法初始化安全输入通道，请重新启动助手。")
            if p.returncode == 91:
                raise RuntimeError("操作超时，请检查网络后再试。")
        data = parse(p.stdout, p.returncode)
        event(action, "ok")
        if action == "auth-info":
            return {"success": True}
        return data
    except subprocess.TimeoutExpired:
        event(action, "timeout")
        raise RuntimeError("等待超时，请检查网络后重试。")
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
            if not f.is_file():
                continue
            try:
                files[f] = ipa_info(f)
            except Exception:  # noqa: BLE001 - isolate unreadable packages and UI data
                files[f] = (f.stem, "未知", "—", "")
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
            raise RuntimeError("下载结果无法识别为完整的 IPA，请重试。")
        if app.get("bundleID") and bid.lower() != app["bundleID"].lower():
            raise RuntimeError("包内应用标识与选择不符，已停止保存。")
        ver = re.sub(r"[^a-zA-Z0-9_.-]", "_", ver)[:40]
        base = f"{stem} {ver}" + (f" ({vid})" if vid else "")
        for i in range(10000):
            dest = folder / (base + ("" if not i else f" ({i})") + ".ipa")
            try:
                temp.rename(dest)  # On Windows this never replaces an existing file.
                return dest
            except FileExistsError:
                continue
        raise RuntimeError("同名文件过多，请更换目录。")
    finally:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass


class Assistant:
    def __init__(self, root):
        self.root = root
        root.title("IPA 助手  ·  ipatool 2.8.3")
        root.configure(bg=BG)
        w, h = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(
            f"{min(1020, w - 48)}x{min(700, h - 96)}+{max(8, (w - 1020) // 2)}+{max(8, (h - 700) // 2 - 16)}"
        )
        root.minsize(800, 535)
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
        top = tk.Frame(root, bg=INK, padx=21, pady=12)
        top.pack(fill="x")
        tk.Label(top, text="IPA 助手", font=(FONT, 16, "bold"), bg=INK, fg="white").pack(
            side="left"
        )
        self.primary = self.btn(top, "登录 Apple 账户", self.login, True)
        self.primary.pack(side="right")
        self.locked = False
        self.logout = self.btn(top, "退出登录", self.revoke)
        self.logout.pack(side="right", padx=(0, 8))
        self.account = tk.Label(top, text="正在检查…", bg=INK, fg="#cddbf0")
        self.account.pack(side="right", padx=13)
        bottom = tk.Frame(root, bg=BG, padx=18, pady=9)
        bottom.pack(side="bottom", fill="x")
        self.btn(bottom, "打开下载目录", self.open_dir, lock=False).pack(side="right")
        self.btn(bottom, "更改目录", self.change_dir).pack(side="right", padx=7)
        self.path = tk.Label(bottom, text=str(self.folder), bg=BG, fg=MUTED, anchor="w")
        self.path.pack(side="left", fill="x", expand=True)
        footer = tk.Frame(root, bg="#e4edfc", padx=15, pady=8)
        footer.pack(side="bottom", fill="x")
        self.cancel = self.btn(footer, "停止查询", self.stop.set, lock=False)
        self.status = tk.Label(
            footer,
            bg="#e4edfc",
            fg="#173e77",
            anchor="w",
            justify="left",
            wraplength=740,
            text="正在检查本地登录状态…",
        )
        self.status.pack(fill="x", expand=True, side="left")
        self.nb = ttk.Notebook(root)
        self.nb.pack(fill="both", expand=True, padx=17, pady=(9, 0))
        store = tk.Frame(self.nb, bg="white", padx=15, pady=12)
        lib = tk.Frame(self.nb, bg="white", padx=15, pady=12)
        self.nb.add(store, text="商店下载")
        self.nb.add(lib, text="本机 IPA")
        self.nb.bind("<<NotebookTabChanged>>", self.tab)
        row = self.row(store)
        self.q = ttk.Entry(row, font=(FONT, 11))
        self.q.pack(side="left", fill="x", expand=True, ipady=5)
        self.q.bind("<Return>", lambda e: self.search())
        self.platform = ttk.Combobox(row, values=["iPhone", "iPad"], state="readonly", width=9)
        self.platform.current(0)
        self.platform.pack(side="left", padx=9, ipady=4)
        self.platform.bind("<<ComboboxSelected>>", lambda e: self.setapps([]))
        self.btn(row, "搜索应用", self.search, True).pack(side="left")
        self.note(
            store, "输入应用名称搜索，或输入 App Store 的数字 ID。选择应用后，点「查看历史版本」。"
        )
        panel = self.row(store, True)
        panel.columnconfigure((0, 1), weight=1, uniform="cols")
        panel.rowconfigure(0, weight=1)
        left = tk.Frame(panel, bg="white")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 9))
        right = tk.Frame(panel, bg="white")
        right.grid(row=0, column=1, sticky="nsew", padx=(9, 0))
        self.title(left, "1    选择应用")
        self.title(right, "2    选择版本")
        lbar = self.row(left, side="bottom", pad=(10, 0))
        self.btn(lbar, "查看历史版本", self.versions, True).pack(side="left")
        self.btn(lbar, "下载最新版", self.latest).pack(side="left", padx=7)
        rbar = self.row(right, side="bottom", pad=(10, 0))
        self.btn(rbar, "下载所选版本", self.selected_download, True).pack(side="right")
        self.btn(rbar, "查询更多版本号", self.more).pack(side="left")
        self.at = self.table(left, [("应用", 140), ("版本", 70), ("应用标识", 150)])
        self.at.bind("<Double-1>", lambda e: self.versions())
        self.at.bind("<<TreeviewSelect>>", self.pick)
        self.vt = self.table(right, [("版本号", 100), ("发布日期", 110), ("版本 ID ↓", 120)])
        self.vt.bind("<Double-1>", lambda e: self.one())
        self.note(
            store,
            "历史版本按 ID 降序排列。双击某行可单独查版本号。只下载已授权的应用，不会自动购买或安装。",
        )
        bar = self.row(lib)
        self.filter = tk.StringVar()
        self.filter.trace_add("write", lambda *_: self.render_local())
        ttk.Entry(bar, textvariable=self.filter).pack(side="left", fill="x", expand=True, ipady=5)
        self.btn(bar, "刷新清单", self.refresh).pack(side="left", padx=8)
        self.btn(bar, "打开所在文件夹", self.reveal, lock=False).pack(side="left")
        self.count = self.note(lib, "按应用名、版本号或文件名筛选。")
        self.lt = self.table(lib, [("应用", 155), ("版本", 90), ("最低 iOS", 80), ("文件名", 350)])
        self.lt.bind("<Double-1>", lambda e: self.reveal())
        self.root.after(80, self.pump)
        self.root.after(120, self.check)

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
                    else "任务未完成，请检查本机文件权限、可用空间和网络。"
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
                    self.say("返回的数据格式异常，请重新选择应用后再试。")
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
                self.say(
                    f"下载中，已写入 {self.temp.stat().st_size / 1048576:.1f} MB，请保持窗口开启…"
                )
            except OSError:
                pass
        self.root.after(125, self.pump)

    def state(self, mode, message):
        global _phrase
        self.logged = mode == "open"
        self.locked = mode == "locked"
        if not self.logged:
            _phrase = None
        self.account.configure(
            text={
                "open": "已登录 · 已解锁",
                "locked": "已保存账户 · 待解锁",
                "missing": "未登录",
                "error": "检查失败",
            }[mode]
        )
        self.primary.configure(
            text={
                "open": "锁定",
                "locked": "解锁",
                "missing": "登录 Apple 账户",
                "error": "重新检查",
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
        self.on_locked("本次解锁已结束。再次使用商店时请点「解锁」，无需重新登录。")

    def unlock(self):
        global _phrase
        if self.busy:
            return
        value = simpledialog.askstring(
            "解锁已保存的账户",
            "请输入首次登录时设置的 ipatool 本地口令（passphrase）。\n不要输入 Apple ID 密码或验证码。\n口令只在本次运行的内存中使用，点「锁定」或退出后清除。",
            show="●",
            parent=self.root,
        )
        if value is None:
            return
        if not value and not messagebox.askyesno(
            "确认空口令", "仅当首次设置时直接按了回车，才使用空口令。要继续吗？", parent=self.root
        ):
            return
        _phrase = value
        self.check()

    def check(self, after_login=None):
        def status():
            try:
                verify()
                run("auth", "info", timeout=15)
                return "open", "本机凭据可用。输入应用名称即可搜索，在线授权以商店返回为准。"
            except Locked as e:
                return "locked", ("登录成功。" if after_login == 0 else "") + str(e)
            except Missing as e:
                return "missing", str(e)
            except RuntimeError as e:
                return "error", str(e)

        def show(result):
            self.state(*result)
            if after_login == 0 and self.locked:
                self.root.after(100, self.unlock)

        self.task("正在检查本机凭据…", status, show)

    def login(self):
        def interactive():
            verify()
            rc = subprocess.call(
                [str(PY), "-I", "-B", str(BASE / "login.py")],
                cwd=BASE,
                creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
            event("login", "completed" if rc == 0 else "cancelled-or-failed")
            return rc

        self.task(
            "请在新弹出的窗口登录。完成后按回车，返回这里解锁已保存的账户。",
            interactive,
            self.check,
        )

    def revoke(self):
        if messagebox.askyesno(
            "退出登录", "清除 ipatool 在这台电脑上的登录凭据？已下载的文件会保留。"
        ):
            self.task("正在退出…", lambda: run("auth", "revoke"), lambda r: self.check())

    def require(self):
        if self.busy:
            return False
        if not self.logged:
            if self.locked:
                self.unlock()
            else:
                self.say("请先点击右上角的按钮检查或登录账户。")
            return False
        return True

    def search(self):
        if not self.require():
            return
        term = self.q.get().strip()
        if not term or term.startswith("-"):
            return self.say("请在搜索框里输入应用名或数字 ID。")
        m = re.fullmatch(
            r"(?:https://apps\.apple\.com/[^?\s]*?/)?(?:id)?([0-9]{5,18})(?:\?.*)?", term
        )
        if m:
            self.setapps([{"name": "App " + m[1], "id": m[1]}])
            return
        platform = self.platform.get().lower()
        self.setapps([])
        self.task(
            "正在搜索当前账户所在地区的 App Store…",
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
            self.say(f"已列出 {len(self.apps)} 个应用。双击应用查看历史版本。")
        else:
            self.say("暂无结果，请换个名称搜索，或直接输入 App Store 数字 ID。")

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
            return self.say("请先搜索并选中应用。")
        self.clear_versions()
        self.chosen = a
        plat = self.platform.get().lower()

        def show(r):
            if self.current() != a:
                return self.say("应用已切换，请重新查看历史版本。")
            ids = {
                str(x)
                for x in r.get("externalVersionIdentifiers", [])
                if re.fullmatch(r"[0-9]{1,19}", str(x))
            }
            for v in sorted(ids, key=int, reverse=True):
                self.vt.insert("", "end", iid=v, values=("双击查询", "—", v))
            if ids:
                self.vt.selection_set(str(max(ids, key=int)))
                self.more(5)
            else:
                self.say("Apple 未返回可下载的历史版本。")

        self.task(
            "正在获取版本列表…",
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
            return self.say("请先点击「查看历史版本」。")
        if not ids:
            return self.say("没有更多待查版本。")
        platform = self.platform.get().lower()

        def update(item):
            if a != self.chosen:
                return
            v, ver, date = item
            self.details[v] = ver
            self.vt.item(v, values=(ver, date, v))
            self.say(
                f"共 {len(self.vt.get_children())} 个版本，已查询 {len(self.details)} 个版本号。"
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
                            r.get("displayVersion") or "未知",
                            str(r.get("releaseDate", ""))[:10] or "—",
                        ),
                    )
                )
                if len(ids) > 1:
                    self.stop.wait(0.35)

        def done(_):
            if a != self.chosen:
                return self.say("应用已切换，请重新查看历史版本。")
            self.say(
                f"共 {len(self.vt.get_children())} 个版本，已查询 {len(self.details)} 个版本号。可双击任意行查询。"
            )
            if then and not self.stop.is_set():
                then()

        self.task(f"共 {len(self.vt.get_children())} 个版本，正在逐个查询版本号…", work, done, True)

    def selected_download(self):
        if not self.require():
            return
        sel = self.vt.selection()
        if not sel or not self.chosen or self.chosen != self.current():
            return self.say("请先选择要下载的历史版本。")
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
            return self.say("请先选择应用。")
        label = self.details.get(v, "未知") + "  ·  ID " + v if v else "最新版"
        if not messagebox.askyesno(
            "确认下载",
            f"{a['name']}   {label}\n\n保存到 {self.folder}\n\n仅下载到电脑，不会在设备上安装。",
        ):
            return
        plat = self.platform.get().lower()

        def done(dest):
            self.say("已保存并检查包内应用信息：" + dest.name)
            if hasattr(self, "scanned"):
                del self.scanned

        self.task(
            "正在请求下载，请保持窗口开启…",
            lambda: download(self.folder, a, v, plat, lambda f: setattr(self, "temp", f)),
            done,
        )

    def open_dir(self):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            os.startfile(self.folder)
        except OSError:
            self.say("无法打开下载目录，请更改目录。")

    def change_dir(self):
        f = filedialog.askdirectory(
            title="本次使用的 IPA 保存目录",
            initialdir=self.folder if self.folder.exists() else self.folder.parent,
        )
        if f:
            self.folder = Path(f)
            self.path.configure(text=str(self.folder))
            if hasattr(self, "scanned"):
                del self.scanned
            self.tab()

    def tab(self, *_):
        if self.nb.index("current") == 1 and not self.busy and not hasattr(self, "scanned"):
            self.refresh()

    def refresh(self):
        if self.busy:
            return
        self.scanned = True

        def done(rows):
            self.local = rows
            self.render_local()
            self.say("只读取 IPA 包内信息，未上传文件。双击一行可打开文件所在位置。")

        self.task("正在读取 iTunes 和下载目录中的 IPA…", lambda: inventory(self.folder), done)

    def render_local(self):
        term = self.filter.get().strip().casefold()
        self.lt.delete(*self.lt.get_children())
        for i, (f, info) in enumerate(self.local):
            if term in " ".join([*info, f.name]).casefold():
                self.lt.insert("", "end", iid=str(i), values=(*info[:3], f.name))
        self.count.configure(
            text=f"显示 {len(self.lt.get_children())} / {len(self.local)} 个安装包    ·    可按名称、版本、应用标识或文件名筛选"
        )

    def reveal(self):
        sel = self.lt.selection()
        if sel:
            file = self.local[int(sel[0])][0]
            if file.is_file():
                subprocess.Popen(["explorer.exe", "/select,", str(file)])
            else:
                self.say("原文件已移动，请刷新清单。")

    def close(self):
        if self.busy:
            self.stop.set()
            return self.say("请先完成或关闭登录窗口，或等待当前操作结束再退出。")
        self.root.destroy()


def main():
    ctypes.windll.user32.SetProcessDPIAware()
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\IPATool_GUI_ZH_283")
    if mutex and ctypes.windll.kernel32.GetLastError() == 183:
        messagebox.showinfo("IPA 助手", "助手已经打开，请在任务栏切换到原窗口。")
        return
    root = tk.Tk()
    Assistant(root)
    root.mainloop()


if __name__ == "__main__":
    main()
