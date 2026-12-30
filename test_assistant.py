"""Offline tests. No user profile, real credentials or network requests required."""

import json
import plistlib
import runpy
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
gui = runpy.run_path(str(ROOT / "assistant.pyw"))["parse"].__globals__
launcher = runpy.run_path(str(ROOT / "launch.py"))["install"].__globals__


class Tests(unittest.TestCase):
    def test_login_states(self):
        for msg, kind in [
            ("keychain passphrase is required", "Locked"),
            ("item could not be found in the keyring", "Missing"),
            ("failed to get item: decrypt", "Locked"),
        ]:
            with self.assertRaises(gui[kind]):
                gui["parse"](json.dumps({"error": msg}).encode(), 1)

    def test_version_response(self):
        data = b'{"success":true,"externalVersionIdentifiers":["17","23"]}'
        self.assertEqual(gui["parse"](data, 0)["externalVersionIdentifiers"], ["17", "23"])

    def test_archive_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base / launcher["ARCHIVE"]).write_bytes(b"not a release")
            with self.assertRaises(ValueError):
                launcher["install"](base)
            self.assertFalse((base / launcher["MEMBER"]).exists())

    def test_download_and_collision(self):
        app = {"name": "Demo", "target": ["--app-id", "123456"], "bundleID": "org.example.demo"}

        def fake(*args, **kwargs):
            self.assertNotIn("--purchase", args)
            self.assertEqual(args[args.index("--external-version-id") + 1], "17")
            with zipfile.ZipFile(args[args.index("--output") + 1], "w") as z:
                z.writestr(
                    "Payload/Demo.app/Info.plist",
                    plistlib.dumps(
                        {
                            "CFBundleDisplayName": "Demo",
                            "CFBundleIdentifier": "org.example.demo",
                            "CFBundleShortVersionString": "1.2",
                            "MinimumOSVersion": "15.0",
                        }
                    ),
                )

        with tempfile.TemporaryDirectory() as folder, patch.dict(gui, run=fake):
            args = (Path(folder), app, "17", "iphone", lambda _: None)
            first = gui["download"](*args)
            second = gui["download"](*args)
            self.assertNotEqual(first, second)
            self.assertEqual(gui["ipa_info"](first), ("Demo", "1.2", "15.0", app["bundleID"]))

    def test_pin_consistency(self):
        self.assertEqual(gui["EXPECTED"], launcher["BINARY_SHA"])
        self.assertEqual(gui["EXE"], ROOT / launcher["MEMBER"])

    def test_local_secret_is_not_an_argument(self):
        with (
            patch.dict(gui, _phrase="local-test-only", verify=lambda: None, event=lambda *_: None),
            patch("subprocess.run") as child,
        ):
            child.return_value.stdout = b'{"success":true}'
            child.return_value.returncode = 0
            gui["run"]("auth", "info")
            self.assertNotIn("local-test-only", str(child.call_args.args))
            self.assertEqual(child.call_args.kwargs["input"], b"local-test-only")


if __name__ == "__main__":
    unittest.main()
