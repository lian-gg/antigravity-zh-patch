# -*- coding: utf-8 -*-
"""Comprehensive integrity verification for patched app.asar.zh and PowerShell scripts."""
import hashlib
import json
import os
import struct
import subprocess
import unittest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATCHED_ASAR = os.path.join(BASE_DIR, "dist", "app.asar.zh")
APP_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Local")),
    "Programs",
    "Antigravity",
)
VERSION_FILE = os.path.join(APP_DIR, "version")
_ver = open(VERSION_FILE, "r", encoding="utf-8").read().strip() if os.path.isfile(VERSION_FILE) else "unknown"
_bak = os.path.join(APP_DIR, "resources", f"app.asar.orig.{_ver}.bak")
OFFICIAL_ASAR = _bak if os.path.isfile(_bak) else os.path.join(APP_DIR, "resources", "app.asar")
PATCHED_FILES = {
    "dist/preload.js",
    "dist/menu.js",
    "dist/tray.js",
    "dist/main.js",
    "dist/loadingOverlay.js",
    "dist/provisionSplash.js",
}


def parse_asar(path):
    f = open(path, "rb")
    s1, s2, s3, json_len = struct.unpack("<IIII", f.read(16))
    assert s1 == 4, f"Invalid pickle size1: {s1}"
    assert s2 == s3 + 4, f"Invalid pickle layout: {s2} vs {s3}"
    header = json.loads(f.read(json_len).decode("utf-8"))
    data_offset = 8 + s2
    return header, data_offset, f


def flatten_files(node, prefix=""):
    out = {}
    for k, v in node.get("files", {}).items():
        p = f"{prefix}/{k}" if prefix else k
        if "files" in v:
            out.update(flatten_files(v, p))
        else:
            out[p] = v
    return out


class TestAsarPatchIntegrity(unittest.TestCase):
    def test_asar_structure_and_unmodified_bytes_identical(self):
        self.assertTrue(os.path.isfile(PATCHED_ASAR), "app.asar.zh missing")
        h_orig, off_orig, f_orig = parse_asar(OFFICIAL_ASAR)
        h_new, off_new, f_new = parse_asar(PATCHED_ASAR)
        try:
            orig_files = flatten_files(h_orig)
            new_files = flatten_files(h_new)
            self.assertEqual(set(orig_files.keys()), set(new_files.keys()), "File tree mismatch!")

            checked_unmodified = 0
            for rel, meta_orig in orig_files.items():
                meta_new = new_files[rel]
                self.assertEqual(bool(meta_orig.get("unpacked")), bool(meta_new.get("unpacked")), rel)
                if meta_orig.get("unpacked"):
                    continue

                f_orig.seek(off_orig + int(meta_orig["offset"]))
                raw_orig = f_orig.read(int(meta_orig["size"]))
                f_new.seek(off_new + int(meta_new["offset"]))
                raw_new = f_new.read(int(meta_new["size"]))

                self.assertEqual(len(raw_new), int(meta_new["size"]), f"Truncated file in patched ASAR: {rel}")

                if rel not in PATCHED_FILES:
                    self.assertEqual(
                        hashlib.sha256(raw_orig).digest(),
                        hashlib.sha256(raw_new).digest(),
                        f"Unmodified file changed unexpectedly: {rel}",
                    )
                    checked_unmodified += 1
                else:
                    text = raw_new.decode("utf-8")
                    if rel == "dist/preload.js":
                        self.assertIn("__AGY_ZH_DICT__", text)
                        self.assertIn("initAntigravityZhI18n", text)
                    elif rel == "dist/menu.js":
                        self.assertIn("新建窗口", text)
                        # Ensure internal lookup anchors are preserved!
                        self.assertIn("item.label === 'Edit'", text)
                        self.assertIn("item.label === 'View'", text)
                        self.assertIn("addItemToSubmenu(menu, 'File'", text)
                        self.assertIn("addItemToSubmenu(menu, 'Help'", text)
                    elif rel == "dist/tray.js":
                        self.assertIn("个智能体运行中", text)
                    elif rel == "dist/main.js":
                        self.assertIn("暂无运行中的智能体", text)
                        self.assertIn("label: '退出'", text)
            self.assertGreater(checked_unmodified, 100)
        finally:
            f_orig.close()
            f_new.close()

    def test_powershell_scripts_bom_and_syntax(self):
        for name in ("apply_zh_patch.ps1", "restore_official.ps1"):
            path = os.path.join(BASE_DIR, name)
            with open(path, "rb") as f:
                raw = f.read()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"{name} must have UTF-8 BOM for PS 5.1")
            text = raw.decode("utf-8-sig")
            for curly in ("\u201c", "\u201d", "\u2018", "\u2019"):
                self.assertNotIn(curly, text, f"Curly quote found in {name}")
            # Parse with PowerShell 5.1 AST parser
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                f"$errors = $null; [System.Management.Automation.Language.Parser]::ParseFile('{path}', [ref]$null, [ref]$errors) | Out-Null; if ($errors.Count -gt 0) {{ $errors | ForEach-Object {{ Write-Error $_ }}; exit 1 }}",
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"PowerShell syntax error in {name}: {res.stderr}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
