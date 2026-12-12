# -*- coding: utf-8 -*-
"""
Antigravity 2.0 Simplified Chinese Localization Patcher.

Reads the official Electron app.asar (read-only), patches:
  1. dist/preload.js  -> injects React-safe DOM i18n runtime + full Chinese dictionary
  2. dist/menu.js     -> translates application menu labels
  3. dist/tray.js     -> translates system tray status text
  4. dist/main.js     -> translates system tray actions
  5. dist/loadingOverlay.js -> translates window control tooltips
  6. dist/provisionSplash.js -> translates WSL setup splash text

Rebuilds a clean patched ASAR archive to tools/antigravity-zh-patch/dist/app.asar.zh
without touching the running Antigravity installation directly.
"""
import hashlib
import json
import os
import struct
import subprocess
import tempfile
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DICT_PATH = os.path.join(SCRIPT_DIR, "dict_zh.json")
RUNTIME_PATH = os.path.join(SCRIPT_DIR, "i18n_runtime.js")
DIST_DIR = os.path.join(SCRIPT_DIR, "dist")
OUT_ASAR = os.path.join(DIST_DIR, "app.asar.zh")
MANIFEST_PATH = os.path.join(DIST_DIR, "patch_manifest.json")

DEFAULT_APP_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Local")),
    "Programs",
    "Antigravity",
)
SRC_ASAR = os.path.join(DEFAULT_APP_DIR, "resources", "app.asar")
VERSION_FILE = os.path.join(DEFAULT_APP_DIR, "version")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_asar(asar_path):
    """Parse an Electron ASAR file into (header_dict, data_offset, raw_file_obj)."""
    f = open(asar_path, "rb")
    size_buf = f.read(16)
    _, header_size_8, _, json_len = struct.unpack("<IIII", size_buf)
    data_offset = 8 + header_size_8
    header_json = f.read(json_len).decode("utf-8")
    header = json.loads(header_json)
    return header, data_offset, f


def write_asar(out_path, header, payload_chunks):
    """Write a valid Electron ASAR archive using Chromium Pickle header format."""
    header_bytes = json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    json_len = len(header_bytes)
    # Pad header JSON to 4-byte boundary as required by Electron ASAR pickle
    pad_len = (4 - (json_len % 4)) % 4
    padded_header = header_bytes + (b"\x00" * pad_len)

    # Pickle layout:
    # uint32: 4 (size of header_size pickle payload)
    # uint32: header_pickle_size = 8 + len(padded_header)
    # uint32: 4 + len(padded_header)
    # uint32: json_len (unpadded byte length)
    header_pickle_size = 8 + len(padded_header)
    inner_size = 4 + len(padded_header)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as out:
        out.write(struct.pack("<IIII", 4, header_pickle_size, inner_size, json_len))
        out.write(padded_header)
        for chunk in payload_chunks:
            out.write(chunk)


def apply_replacements(text, replacements, rel_path):
    hits = 0
    for old, new in replacements:
        if old in text:
            text = text.replace(old, new)
            hits += 1
        else:
            print(f"  [WARN] Pattern not found in {rel_path}: {old[:60]!r}")
    print(f"  [OK] {rel_path}: {hits}/{len(replacements)} replacements applied")
    return text


def build_preload_injection():
    with open(DICT_PATH, "r", encoding="utf-8") as f:
        dict_data = json.load(f)
    with open(RUNTIME_PATH, "r", encoding="utf-8") as f:
        runtime_src = f.read()

    dict_json = json.dumps(dict_data, ensure_ascii=False, separators=(",", ":"))
    banner = "\n\n// === Antigravity Simplified Chinese Localization Runtime ===\n"
    injected = f"{banner}var __AGY_ZH_DICT__ = {dict_json};\n{runtime_src}\n"
    return injected, len(dict_data.get("exact", {})), len(dict_data.get("patterns", []))


def patch_file_content(rel_path, raw_bytes, preload_injection):
    text = raw_bytes.decode("utf-8")

    if rel_path == "dist/preload.js":
        if "__AGY_ZH_DICT__" in text:
            print("  [INFO] dist/preload.js already contains __AGY_ZH_DICT__, skipping duplicate injection")
            return raw_bytes
        patched = text + preload_injection
        print(f"  [OK] dist/preload.js: injected i18n runtime (+{len(preload_injection):,} chars)")
        return patched.encode("utf-8")

    if rel_path == "dist/menu.js":
        return apply_replacements(
            text,
            [
                ("label: 'New Window',", "label: '新建窗口',"),
                ("label: 'Docs',", "label: '官方文档',"),
                ("label: 'Connect to WSL',", "label: '连接到 WSL',"),
                ("label: 'Reopen Locally',", "label: '在本地重新打开',"),
                ("label: item.label || 'Actual Size',", "label: '实际大小',"),
                ("label: item.label || 'Zoom In',", "label: '放大',"),
                ("label: 'Zoom In',", "label: '放大',"),
                ("label: item.label || 'Zoom Out',", "label: '缩小',"),
                ("label: item.label || 'Toggle Developer Tools',", "label: '切换开发者工具',"),
            ],
            rel_path,
        ).encode("utf-8")

    if rel_path == "dist/tray.js":
        return apply_replacements(
            text,
            [
                (
                    "function formatRunningAgentsLabel(count) {\n"
                    "    return ((count > 0 ? `${count}` : 'No') +\n"
                    "        ' agent' +\n"
                    "        (count === 1 ? '' : 's') +\n"
                    "        ' running');\n"
                    "}",
                    "function formatRunningAgentsLabel(count) {\n"
                    "    return count > 0 ? `${count} 个智能体运行中` : '暂无运行中的智能体';\n"
                    "}",
                ),
            ],
            rel_path,
        ).encode("utf-8")

    if rel_path == "dist/main.js":
        return apply_replacements(
            text,
            [
                ("label: 'No agents running',", "label: '暂无运行中的智能体',"),
                ("label: `Open ${electron_1.app.getName()}`,", "label: `打开 ${electron_1.app.getName()}`,") ,
                ("label: 'Quit',", "label: '退出',"),
            ],
            rel_path,
        ).encode("utf-8")

    if rel_path == "dist/loadingOverlay.js":
        return apply_replacements(
            text,
            [
                ("minimize: 'Minimize',", "minimize: '最小化',"),
                ("maximize: 'Maximize',", "maximize: '最大化',"),
                ("close: 'Close',", "close: '关闭',"),
            ],
            rel_path,
        ).encode("utf-8")

    if rel_path == "dist/provisionSplash.js":
        return apply_replacements(
            text,
            [
                ("<div>Setting up WSL: ${escapeHtml(distro)}</div>", "<div>正在配置 WSL：${escapeHtml(distro)}</div>"),
            ],
            rel_path,
        ).encode("utf-8")

    return raw_bytes


def find_node_runner():
    """Return (cmd_prefix, env_override) using system node or Antigravity.exe in RunAsNode mode."""
    import shutil

    node_bin = shutil.which("node")
    if node_bin:
        return [node_bin], None
    agy_exe = os.path.join(DEFAULT_APP_DIR, "Antigravity.exe")
    if os.path.isfile(agy_exe):
        env = dict(os.environ)
        env["ELECTRON_RUN_AS_NODE"] = "1"
        return [agy_exe], env
    raise RuntimeError("Neither node nor Antigravity.exe found for JS syntax verification")


def verify_js_syntax(patched_files):
    """Run `--check` on every patched JS file using Node/Electron V8 to guarantee zero syntax errors."""
    cmd_prefix, env = find_node_runner()
    with tempfile.TemporaryDirectory(prefix="agy_zh_check_") as tmpdir:
        for rel_path, content in patched_files.items():
            tmp_file = os.path.join(tmpdir, rel_path.replace("/", "_"))
            with open(tmp_file, "wb") as f:
                f.write(content)
            res = subprocess.run(cmd_prefix + ["--check", tmp_file], capture_output=True, text=True, env=env)
            if res.returncode != 0:
                raise RuntimeError(f"Syntax check failed for {rel_path}:\n{res.stderr}")
            print(f"  [PASS] --check {rel_path}")


def inspect_asar_meta(asar_path):
    """Return (pkg_version, is_already_patched) by reading package.json & dist/preload.js."""
    header, data_offset, f = read_asar(asar_path)
    try:
        pkg_ver = "unknown"
        pkg_node = header.get("files", {}).get("package.json")
        if pkg_node and not pkg_node.get("unpacked"):
            f.seek(data_offset + int(pkg_node["offset"]))
            pkg = json.loads(f.read(int(pkg_node["size"])).decode("utf-8"))
            pkg_ver = pkg.get("version", "unknown")

        already_patched = False
        preload_node = header.get("files", {}).get("dist", {}).get("files", {}).get("preload.js")
        if preload_node and not preload_node.get("unpacked"):
            f.seek(data_offset + int(preload_node["offset"]))
            raw_preload = f.read(int(preload_node["size"]))
            already_patched = b"__AGY_ZH_DICT__" in raw_preload
        return pkg_ver, already_patched
    finally:
        f.close()


def resolve_source_asar():
    """
    Pick the clean official app.asar:
    - If installed resources/app.asar is NOT patched (e.g. fresh install or after official auto-update), use it directly!
    - If installed resources/app.asar IS already patched, use the matching/latest official backup .bak file.
    """
    if not os.path.isfile(SRC_ASAR):
        raise FileNotFoundError(f"Official app.asar not found: {SRC_ASAR}")

    pkg_ver, already_patched = inspect_asar_meta(SRC_ASAR)
    if not already_patched:
        return SRC_ASAR, pkg_ver

    res_dir = os.path.dirname(SRC_ASAR)
    baks = [
        os.path.join(res_dir, fn)
        for fn in os.listdir(res_dir)
        if fn.startswith("app.asar.orig.") and fn.endswith(".bak")
    ]
    baks.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    for bak in baks:
        b_ver, b_patched = inspect_asar_meta(bak)
        if not b_patched:
            return bak, b_ver

    raise RuntimeError(
        "Installed app.asar is already patched and no clean official backup (.bak) was found."
    )


def main():
    electron_version = "unknown"
    if os.path.isfile(VERSION_FILE):
        with open(VERSION_FILE, "r", encoding="utf-8") as vf:
            electron_version = vf.read().strip()

    source_asar, app_version = resolve_source_asar()

    print(f"Antigravity version: {app_version} (Electron {electron_version})")
    print(f"Reading official ASAR: {source_asar}")
    src_sha256 = sha256_file(source_asar)

    preload_injection, exact_count, pattern_count = build_preload_injection()
    target_paths = {
        "dist/preload.js",
        "dist/menu.js",
        "dist/tray.js",
        "dist/main.js",
        "dist/loadingOverlay.js",
        "dist/provisionSplash.js",
    }

    header, data_offset, src_f = read_asar(source_asar)
    payload_chunks = []
    cur_offset = 0
    patched_js_contents = {}

    def rebuild_node(node, prefix=""):
        nonlocal cur_offset
        if "files" in node:
            new_files = {}
            for name, child in node["files"].items():
                rel = f"{prefix}/{name}" if prefix else name
                new_files[name] = rebuild_node(child, rel)
            out_node = dict(node)
            out_node["files"] = new_files
            return out_node

        # File entry
        out_node = dict(node)
        if node.get("unpacked"):
            return out_node

        old_offset = int(node["offset"])
        old_size = int(node["size"])
        src_f.seek(data_offset + old_offset)
        raw = src_f.read(old_size)

        if prefix in target_paths:
            raw = patch_file_content(prefix, raw, preload_injection)
            patched_js_contents[prefix] = raw

        out_node["offset"] = str(cur_offset)
        out_node["size"] = len(raw)
        # Recompute integrity hash if present in original ASAR metadata
        if "integrity" in out_node and prefix in target_paths:
            # Update sha256 & block hashes cleanly
            block_size = out_node["integrity"].get("blockSize", 4 * 1024 * 1024)
            blocks = [
                hashlib.sha256(raw[i : i + block_size]).hexdigest()
                for i in range(0, max(1, len(raw)), block_size)
            ]
            out_node["integrity"] = {
                "algorithm": "SHA256",
                "hash": hashlib.sha256(raw).hexdigest(),
                "blockSize": block_size,
                "blocks": blocks,
            }

        payload_chunks.append(raw)
        cur_offset += len(raw)
        return out_node

    try:
        new_header = rebuild_node(header)
    finally:
        src_f.close()

    print("\nVerifying patched JS syntax with Node.js...")
    verify_js_syntax(patched_js_contents)

    print(f"\nWriting patched ASAR -> {OUT_ASAR}")
    write_asar(OUT_ASAR, new_header, payload_chunks)
    out_sha256 = sha256_file(OUT_ASAR)

    manifest = {
        "app_version": app_version,
        "electron_version": electron_version,
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "source_asar": source_asar,
        "source_sha256": src_sha256,
        "patched_asar": OUT_ASAR,
        "patched_sha256": out_sha256,
        "dict_exact_entries": exact_count,
        "dict_regex_patterns": pattern_count,
        "patched_files": sorted(patched_js_contents.keys()),
    }
    with open(MANIFEST_PATH, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, ensure_ascii=False, indent=2)

    print(f"\nSUCCESS! Built patched app.asar.zh ({os.path.getsize(OUT_ASAR):,} bytes)")
    print(f"Manifest saved to: {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
