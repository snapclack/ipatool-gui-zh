"""Windows GUI regression checks. Isolated, offline and no real Apple account."""

import runpy
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

gui = runpy.run_path(str(Path(__file__).with_name("assistant.pyw")))["main"].__globals__
g = gui["guide"]


class Interface(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.root = gui["tk"].Tk()
        self.root.withdraw()
        def shutdown():
            for job in self.root.tk.call("after", "info"):
                self.root.after_cancel(job)
            self.root.destroy()

        self.addCleanup(shutdown)
        self.failures = []
        self.root.report_callback_exception = lambda *a: self.failures.append(a)
        for context in [
            patch.object(g, "CONFIG", self.folder / "language.txt"),
            patch.dict(
                gui,
                LANG="zh",
                MODE="zh",
                verify=lambda: None,
                run=self.fake,
                event=lambda *_: None,
                inventory=lambda folder: [],
            ),
        ]:
            context.start()
            self.addCleanup(context.stop)
        self.app = gui["Assistant"](self.root)
        self.wait()

    def fake(self, *args, **kwargs):
        if args[0] == "auth":
            raise gui["Missing"]("test")
        raise AssertionError("unexpected action")

    def wait(self):
        for i in range(150):
            self.root.update()
            if i >= 15 and not self.app.busy:
                break
            time.sleep(0.013)
        self.assertFalse(self.app.busy)
        self.assertFalse(self.failures, self.failures)

    def test_follow_windows(self):
        self.assertEqual(g.resolve("auto", 0x0804), "zh")
        self.assertEqual(g.resolve("auto", 0x0404), "zh")
        self.assertEqual(g.resolve("auto", 0x1004), "zh")
        self.assertEqual(g.resolve("auto", 0x0409), "en")
        self.assertEqual(g.resolve("auto", 0x0411), "en")
        self.assertEqual(g.resolve("zh", 0x0409), "zh")
        for lang in ("zh", "en"):
            self.assertEqual(len(g.steps(lang)), 5)
            self.assertIn("passphrase", g.steps(lang)[3][0])

    def test_resources(self):
        self.assertEqual(len(gui["resources"]()), 5)
        for i in range(5):
            self.assertTrue(gui["resource_url"](i, "", "en").startswith("https://"))
        self.assertEqual(
            gui["resource_url"](2, "414478124", "CN"), "https://apps.apple.com/cn/app/id414478124"
        )
        self.assertEqual(
            gui["resource_url"](1, "414478124", "US"),
            "https://www.qimai.cn/app/version/appid/414478124/country/us",
        )
        self.assertNotIn("bad", gui["resource_url"](1, "bad/123", "bad"))
        self.app.setapps([{"id": 123456, "name": "Demo"}])
        self.app.country.set("CN")
        with patch.object(gui["os"], "startfile") as op:
            self.app.visit(2)
            op.assert_called_once_with("https://apps.apple.com/cn/app/id123456")

    def test_receipt_and_switch(self):
        a = self.app
        a.folder = self.folder
        a.state("open", "ready")
        a.q.insert(0, "Demo")
        a.setapps([{"id": 123456, "name": "Demo"}])
        self.root.update()
        a.chosen = a.current()
        a.details = {"456": "3.0"}
        a.vt.insert("", "end", iid="456", values=("3.0", "2026-06-01", "456"))
        a.vt.selection_set("456")
        path = self.folder / "Demo 3.0.ipa"
        path.write_bytes(b"sample")
        with (
            patch.dict(gui, download=lambda *args: path),
            patch.object(gui["messagebox"], "askyesno", return_value=True),
        ):
            a.selected_download()
            self.wait()
        self.assertIn("下载并保存成功", a.saved_label["text"])
        self.assertIn(path.name, a.saved_label["text"])
        self.assertEqual(a.saved_bar.winfo_manager(), "pack")
        a.nb.select(1)
        self.wait()
        self.assertEqual(a.last_file, path)
        for lang, index in [("en", 2), ("zh", 1), ("en", 2)]:
            a.language.current(index)
            a.change_language()
            self.wait()
            self.assertEqual(g.preference(), lang)
            self.assertTrue(a.logged)
            self.assertEqual(a.current()["name"], "Demo")
            self.assertEqual(a.vt.selection(), ("456",))
            self.assertEqual(a.q.get(), "Demo")
            self.assertEqual(a.folder, self.folder)
            self.assertIn(
                "Downloaded and saved" if lang == "en" else "下载并保存成功", a.saved_label["text"]
            )
            self.assertEqual(a.nb.tab(3, "text"), "Sign-in guide" if lang == "en" else "登录指南")
        with patch.object(gui["subprocess"], "Popen") as proc:
            a.locate_saved()
            self.assertIn(str(path), proc.call_args.args[0])
        a.dismiss_success()
        self.assertFalse(a.saved_bar.winfo_manager())
        self.assertIsNone(a.last_file)

    def test_failure_does_not_show_success(self):
        a = self.app
        a.state("open", "ready")
        a.setapps([{"id": 123456, "name": "Demo"}])
        self.root.update()

        def fail(*args):
            raise RuntimeError("failure")

        with (
            patch.dict(gui, download=fail),
            patch.object(gui["messagebox"], "askyesno", return_value=True),
        ):
            a.latest()
            self.wait()
        self.assertFalse(a.saved_bar.winfo_manager())
        self.assertEqual(a.status["text"], "failure")
