#!/usr/bin/env python3
"""
AROMA-Next-Installer (ANI) Reusable GitHub Action Packager.
Zero external dependencies (Python 3 stdlib only).

Downloads the chosen Miustone/AROMA-Next-Installer release asset (or uses a local
ZIP via --local-release-zip for offline testing), extracts ANI binaries + UI assets
(themes, Material 3 You icons, OFL fonts, dispatcher scripts), overlays the caller's
source_dir on top, normalizes LF line endings, and sets Unix 0755/0644 permissions.
"""

import argparse
import fnmatch
import json
import os
import re
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ANI_REGISTERED_FUNCS = {
    "setcolor", "ini_set", "ini_get", "calibrate", "calibrate_matrix", "calibtool",
    "theme", "accent", "is_volkey", "fontload", "fontresload", "loadlang", "lang",
    "getvar", "setvar", "appendvar", "prependvar", "file_getprop", "prop", "zipprop",
    "resprop", "sysprop", "property_get", "writetmpfile", "write", "readtmpfile", "read",
    "ziptotmp", "restotmp", "readfile", "readfile_aroma", "zipread", "resread",
    "zipexec", "resexec", "run_program", "exec", "anisplash", "splash", "checkbox",
    "form", "selectbox", "textbox", "viewbox", "checkviewbox", "agreebox", "menubox",
    "slider", "inputbox", "summary", "preset_save", "preset_load", "sound",
    "net_status", "require_network", "handover_to_recovery", "live_appearance", "install", "filemanager",
    "alert", "textdialog", "confirm", "getdisksize", "getdiskfree", "getdiskusedpercent",
    "cmp", "cal", "iif", "exit", "pleasewait", "reboot", "back", "goto", "gotolabel",
    "include", "eval",
}

ANI_BUILTIN_ICONS = {
    "@welcome", "@install", "@installbutton", "@customize", "@personalize", "@apps",
    "@info", "@alert", "@confirm", "@update", "@license", "@agreement", "@default",
    "@next", "@back", "@finish", "@menu",
}


def lint_aroma_config_bytes(name: str, raw: bytes) -> None:
    errors: list[str] = []
    if len(raw) >= 65536:
        errors.append(f"{name}: exceeds 65536-byte limit ({len(raw)} bytes)")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SystemExit(f"[ani-lint] {name}: invalid UTF-8 ({exc})")

    i, n = 0, len(text)
    in_str, depth = False, 0
    cur_str: list[str] = []
    strings: list[str] = []
    code_chars: list[str] = []
    while i < n:
        ch = text[i]
        if in_str:
            if ch == "\\" and i + 1 < n:
                cur_str.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
                strings.append("".join(cur_str))
                cur_str = []
                code_chars.append('""')
                i += 1
                continue
            cur_str.append(ch)
            i += 1
            continue
        if ch == "#":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == '"':
            in_str = True
            cur_str = []
            i += 1
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                errors.append(f"{name}: unmatched ')'")
                depth = 0
        code_chars.append(ch)
        i += 1

    if in_str:
        errors.append(f"{name}: unterminated string literal")
    if depth != 0:
        errors.append(f"{name}: unbalanced parentheses (depth={depth})")

    stripped = "".join(code_chars)
    ifs = len(re.findall(r"\bif\b", stripped))
    endifs = len(re.findall(r"\bendif\b", stripped))
    if ifs != endifs:
        errors.append(f"{name}: unbalanced if/endif (if={ifs}, endif={endifs})")

    funcs = set(re.findall(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s*\(", stripped)) - {"if"}
    unknown = sorted(funcs - ANI_REGISTERED_FUNCS)
    if unknown:
        errors.append(f"{name}: unregistered Edify function(s): {', '.join(unknown)}")

    for s in strings:
        if s.startswith("@") and len(s) > 1 and " " not in s and not s.startswith("@center"):
            if s not in ANI_BUILTIN_ICONS:
                print(f"[ani-lint WARN] {name}: non-builtin icon '{s}'")

    if errors:
        raise SystemExit("[ani-lint FAIL]\n  " + "\n  ".join(errors))
    print(f"[ani-lint OK] {name} ({len(funcs)} funcs, {ifs} if/endif, {len(raw)} bytes)")

UPSTREAM_REPO = "Miustone/AROMA-Next-Installer"

TEMPLATE_ASSET = {
    "magisk": "AROMA-Next-Magisk-Template.zip",
    "installer": "AROMA-Next-Installer.zip",
    "anykernel3": "AROMA-Next-Installer.zip",
    "none": "AROMA-Next-Installer.zip",
}

DEFAULT_EXCLUDES = [
    ".git",
    ".git/*",
    ".github",
    ".github/*",
    "dist",
    "dist/*",
    "__pycache__",
    "__pycache__/*",
    ".DS_Store",
    "Thumbs.db",
]

LF_SUFFIXES = {".sh", ".edify", ".prop", ".lang", ".txt", ".rc"}
LF_NAMES = {"aroma-config", "updater-script", "update-binary", "update-binary-installer", "magisk-installer"}
EXEC_NAMES = {
    "update-binary",
    "update-binary-installer",
    "magisk-installer",
    "aroma_installer-arm64",
    "aroma_installer-arm32",
    "aroma_installer-x86_64",
    "busybox",
    "magiskboot",
    "magiskpolicy",
    "fec",
    "httools_static",
    "lptools_static",
    "snapshotupdater_static",
    "tinymix_ext",
    "smalipatcher-native-arm64",
    "smalipatcher-native-arm32",
    "ksud",
    "kptools",
    "sleep",
}


def gh_request(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "aroma-next-action/1.0"})
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def download_release_zip(version: str, asset_name: str, dest: Path) -> str:
    if version.lower() == "latest":
        api_url = f"https://api.github.com/repos/{UPSTREAM_REPO}/releases/latest"
    else:
        api_url = f"https://api.github.com/repos/{UPSTREAM_REPO}/releases/tags/{version}"

    meta = json.loads(gh_request(api_url).decode("utf-8"))
    tag = meta.get("tag_name", version)
    assets = meta.get("assets", [])
    dl_url = None
    for a in assets:
        if a.get("name") == asset_name:
            dl_url = a.get("browser_download_url")
            break
    if not dl_url:
        avail = [a.get("name") for a in assets]
        raise SystemExit(f"Asset '{asset_name}' not found in {UPSTREAM_REPO} release '{tag}'. Available: {avail}")

    print(f"[ani] Downloading {asset_name} ({tag})...")
    dest.write_bytes(gh_request(dl_url))
    return tag


def should_include_from_release(arc: str, template: str, archs: set[str]) -> bool:
    if arc.startswith("META-INF/com/google/android/bin/aroma_installer-"):
        arch = arc.rsplit("-", 1)[-1]
        return arch in archs

    if arc.startswith("META-INF/com/google/android/aroma/"):
        # Always include UI assets (icons, themes, ttf, langs, fonts, splash)
        # Skip sample demo scripts from base zip
        if arc.endswith((".edify", "changelog.txt")):
            return False
        return True

    if template == "magisk":
        return arc in {
            "META-INF/com/google/android/update-binary",
            "META-INF/com/google/android/magisk-installer",
            "META-INF/com/google/android/aroma-mod-lib.sh",
            "META-INF/com/google/android/updater-script",
        }
    if template == "installer":
        return arc in {
            "META-INF/com/google/android/update-binary",
            "META-INF/com/google/android/update-binary-installer",
            "META-INF/com/google/android/updater-script",
        }
    if template == "anykernel3":
        # AnyKernel3 brings its own update-binary & update-binary-installer; we supply ANI assets + binaries
        return False
    return False


def is_excluded(rel: str, patterns: list[str]) -> bool:
    parts = rel.split("/")
    for pat in patterns:
        if fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(parts[-1], pat):
            return True
        if any(fnmatch.fnmatch("/".join(parts[: i + 1]), pat) for i in range(len(parts))):
            return True
    return False


def maybe_normalize_lf(rel: str, data: bytes, enabled: bool) -> bytes:
    if not enabled:
        return data
    p = Path(rel)
    if p.name in LF_NAMES or p.suffix in LF_SUFFIXES:
        return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return data


def mode_for(rel: str) -> int:
    p = Path(rel)
    if p.name in EXEC_NAMES or p.suffix == ".sh":
        return 0o755
    return 0o644


def main() -> None:
    ap = argparse.ArgumentParser(description="Package a flashable ZIP with AROMA-Next-Installer")
    ap.add_argument("--source-dir", default=".")
    ap.add_argument("--template", default="magisk", choices=["magisk", "anykernel3", "installer", "none"])
    ap.add_argument("--aroma-version", default="latest")
    ap.add_argument("--architectures", default="arm64,arm32")
    ap.add_argument("--output-zip", default="dist/aroma-next-package.zip")
    ap.add_argument("--normalize-lf", default="true")
    ap.add_argument("--check-config", default="true")
    ap.add_argument("--universal-root-app", default="true")
    ap.add_argument("--local-release-zip", default="", help="Optional local ANI release ZIP (offline mode)")
    args = ap.parse_args()

    src_dir = Path(args.source_dir).resolve()
    if not src_dir.is_dir():
        raise SystemExit(f"source_dir does not exist: {src_dir}")

    archs = {a.strip() for a in args.architectures.split(",") if a.strip()}
    norm_lf = args.normalize_lf.strip().lower() in ("1", "true", "yes")
    check_cfg = args.check_config.strip().lower() in ("1", "true", "yes")
    univ_root = args.universal_root_app.strip().lower() in ("1", "true", "yes")

    extra_excludes = [line.strip() for line in os.environ.get("INPUT_EXCLUDE", "").splitlines() if line.strip()]
    excludes = DEFAULT_EXCLUDES + extra_excludes

    entries: dict[str, tuple[bytes, int]] = {}
    resolved_tag = args.aroma_version

    with tempfile.TemporaryDirectory() as tmp:
        if args.local_release_zip:
            rel_zip = Path(args.local_release_zip).resolve()
            resolved_tag = f"local:{rel_zip.name}"
        else:
            asset_name = TEMPLATE_ASSET[args.template]
            rel_zip = Path(tmp) / asset_name
            resolved_tag = download_release_zip(args.aroma_version, asset_name, rel_zip)

        with zipfile.ZipFile(rel_zip, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                arc = info.filename
                if should_include_from_release(arc, args.template, archs):
                    data = maybe_normalize_lf(arc, zf.read(info), norm_lf)
                    entries[arc] = (data, mode_for(arc))

    # Overlay user's source_dir (takes precedence over template defaults!)
    for p in sorted(src_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(src_dir).as_posix()
        if is_excluded(rel, excludes):
            continue
        data = maybe_normalize_lf(rel, p.read_bytes(), norm_lf)
        entries[rel] = (data, mode_for(rel))

    if check_cfg:
        cfg_key = "META-INF/com/google/android/aroma-config"
        if cfg_key in entries:
            lint_aroma_config_bytes(cfg_key, entries[cfg_key][0])

    # Universal Root-App Bridge: allow anykernel3 / installer ZIPs without a native module.prop
    # to be opened & flashed directly inside Magisk, KernelSU & APatch Manager with full Touch GUI!
    # Magisk runs update-binary directly (leaves no module); KernelSU/APatch run SKIPUNZIP=1 customize.sh
    # which invokes update-binary and self-marks $MODPATH/remove so zero stub module stays behind.
    out_zip = Path(args.output_zip).resolve()
    if (
        univ_root
        and args.template in ("anykernel3", "installer")
        and "META-INF/com/google/android/update-binary" in entries
    ):
        gh_repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
        owner = gh_repo.split("/", 1)[0] if "/" in gh_repo else "AROMA-Next"
        proj_name = gh_repo.split("/", 1)[1] if "/" in gh_repo else out_zip.stem
        slug = re.sub(r"[^a-z0-9_]+", "_", proj_name.lower()).strip("_") or "package"
        mod_id = f"ani_pkg_{slug}"[:48]
        if "module.prop" not in entries:
            mprop = (
                f"id={mod_id}\n"
                f"name={proj_name} (AROMA-Next)\n"
                f"version={resolved_tag}\n"
                f"versionCode=1\n"
                f"author={owner}\n"
                f"description=Universal AROMA-Next package (launches directly in Magisk, KernelSU, APatch & Custom Recovery; auto-cleans stub).\n"
            )
            entries["module.prop"] = (mprop.encode("utf-8"), 0o644)
        if "customize.sh" not in entries:
            cbridge = (
                "# Auto-generated by Miustone/aroma-next-action (Universal Root-App Bridge)\n"
                "# KernelSU & APatch invoke customize.sh; Magisk & Recovery invoke update-binary directly.\n"
                "SKIPUNZIP=1\n"
                "\n"
                "BRIDGE_TMP=\"${TMPDIR:-/dev/tmp}/ani-bridge-$$\"\n"
                "rm -rf \"$BRIDGE_TMP\"\n"
                "mkdir -p \"$BRIDGE_TMP\"\n"
                "\n"
                "unzip -o \"$ZIPFILE\" \"META-INF/com/google/android/update-binary\" -d \"$BRIDGE_TMP\" >/dev/null 2>&1\n"
                "if [ -f \"$BRIDGE_TMP/META-INF/com/google/android/update-binary\" ]; then\n"
                "  chmod 755 \"$BRIDGE_TMP/META-INF/com/google/android/update-binary\"\n"
                "  export BOOTMODE=true AROMA_PLAIN=1\n"
                "  sh \"$BRIDGE_TMP/META-INF/com/google/android/update-binary\" 3 1 \"$ZIPFILE\"\n"
                "  BRIDGE_RC=$?\n"
                "else\n"
                "  ui_print \"! AROMA-Next bridge: update-binary not found in ZIP.\"\n"
                "  BRIDGE_RC=1\n"
                "fi\n"
                "\n"
                "rm -rf \"$BRIDGE_TMP\" 2>/dev/null || true\n"
                "[ -n \"$MODPATH\" ] && [ -d \"$MODPATH\" ] && touch \"$MODPATH/remove\" 2>/dev/null || true\n"
                "[ \"$BRIDGE_RC\" -eq 0 ] || abort \"! Installer exited with status $BRIDGE_RC\"\n"
            )
            entries["customize.sh"] = (cbridge.encode("utf-8"), 0o755)
        print(f"[ani] Injected Universal Root-App Bridge (module.prop id={mod_id} + SKIPUNZIP=1 customize.sh)")

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for arc in sorted(entries.keys()):
            data, mode = entries[arc]
            zi = zipfile.ZipInfo(arc)
            zi.external_attr = mode << 16
            zf.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED)

    size = out_zip.stat().st_size
    print(f"[ani] Packaged {out_zip} ({size:,} bytes, {len(entries)} entries, ANI {resolved_tag})")

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"zip_path={out_zip}\n")
            f.write(f"zip_size={size}\n")
            f.write(f"aroma_release={resolved_tag}\n")


if __name__ == "__main__":
    main()
