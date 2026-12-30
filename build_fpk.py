#!/usr/bin/env python3
"""Build the fnOS FPK package for downloader-gateway.

The app skeleton lives in ``fnos.downloader-gateway/`` and contains only the
basic FPK resources (manifest, cmd scripts, icons, UI assets). This script
merges the skeleton with the project's Python sources, UI build output, the
yt-dlp standalone binary (downloaded from GitHub releases) and a pip-compatible
requirements.txt (exported from uv.lock) into a packaging directory under
``build/``, then invokes ``fnpack build`` to produce the ``.fpk`` file.

Python dependencies are NOT bundled: this script uses ``uv export`` to
generate ``app/requirements.txt`` from the lock file, and at install/upgrade
time ``cmd/install_callback`` / ``cmd/upgrade_callback`` create a virtual
environment with the host Python and install the dependencies from that file
via pip.

Usage:
    python build_fpk.py                 # merge sources and build the fpk
    python build_fpk.py --no-fnpack     # only merge sources, skip fnpack
    python build_fpk.py --version 1.2.0 # override manifest version
    python build_fpk.py --ytdlp-version 2026.12.12 # pin yt-dlp release
    python build_fpk.py --proxy http://127.0.0.1:7890 # download via proxy

Downloads honor the --proxy option, or the ALL_PROXY / HTTPS_PROXY /
HTTP_PROXY environment variables (in that order of precedence).

yt-dlp downloads are cached under build/cache/ keyed by version; a cached
binary is reused on subsequent builds instead of downloading again.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parent
SKELETON = ROOT / "fnos.downloader-gateway"
BUILD_DIR = ROOT / "build"
PACK_DIR = BUILD_DIR / SKELETON.name
# yt-dlp download cache, keyed by version; survives PACK_DIR wipes.
CACHE_DIR = BUILD_DIR / "cache"

# Pinned yt-dlp standalone release (zipapp, runs on any python3 >= 3.9).
YTDLP_VERSION = "2026.12.12"
YTDLP_URL = (
    "https://github.com/yt-dlp/yt-dlp/releases/download/"
    f"{YTDLP_VERSION}/yt-dlp"
)

# Files/dirs that must never end up in the package.
IGNORE_NAMES = {"__pycache__", "*.pyc", ".git", ".DS_Store"}


def log(msg: str) -> None:
    print(f"[build_fpk] {msg}")


def fail(msg: str) -> NoReturn:
    print(f"[build_fpk] ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def copy_tree(src: Path, dst: Path) -> None:
    """Copy a tree, skipping __pycache__ and other junk."""
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns(*IGNORE_NAMES),
        dirs_exist_ok=True,
    )


def merge_skeleton() -> None:
    """Copy the skeleton into the packaging directory."""
    if not SKELETON.is_dir():
        fail(f"skeleton directory not found: {SKELETON}")
    if PACK_DIR.exists():
        shutil.rmtree(PACK_DIR)
    copy_tree(SKELETON, PACK_DIR)
    log(f"skeleton copied -> {PACK_DIR}")


def merge_python_sources() -> None:
    """Copy top-level *.py modules into app/."""
    app_dir = PACK_DIR / "app"
    modules = sorted(m for m in ROOT.glob("*.py") if m != Path(__file__).resolve())
    if not modules:
        fail("no top-level *.py modules found to package")
    for mod in modules:
        shutil.copy2(mod, app_dir / mod.name)
    log(f"copied {len(modules)} python modules -> app/")


def merge_plugins() -> None:
    """Copy the plugins/ directory into app/plugins/."""
    src = ROOT / "plugins"
    if not src.is_dir():
        fail(f"plugins directory not found: {src}")
    copy_tree(src, PACK_DIR / "app" / "plugins")
    names = sorted(p.name for p in src.iterdir() if p.is_dir())
    log(f"copied plugins ({', '.join(names)}) -> app/plugins/")


def resolve_proxy(cli_proxy: str | None) -> str | None:
    """Pick a proxy: --proxy wins, then ALL_PROXY / HTTPS_PROXY / HTTP_PROXY."""
    if cli_proxy:
        return cli_proxy
    for var in ("ALL_PROXY", "HTTPS_PROXY", "HTTP_PROXY"):
        # os.environ is case-insensitive on Windows but not on Linux.
        value = os.environ.get(var) or os.environ.get(var.lower())
        if value:
            return value
    return None


def fetch_ytdlp(version: str, proxy: str | None = None) -> None:
    """Place the yt-dlp standalone binary into app/bin, using a version cache.

    Downloads are cached under build/cache/yt-dlp-<version>; if the cached
    file already exists it is reused instead of downloading again.
    """
    dest = PACK_DIR / "app" / "bin" / "yt-dlp"
    dest.parent.mkdir(parents=True, exist_ok=True)
    cached = CACHE_DIR / f"yt-dlp-{version}"
    if cached.is_file():
        shutil.copy2(cached, dest)
        size_mb = cached.stat().st_size / 1024 / 1024
        log(f"yt-dlp {version} from cache -> app/bin/yt-dlp ({size_mb:.1f} MB)")
        return

    url = YTDLP_URL if version == YTDLP_VERSION else YTDLP_URL.replace(
        YTDLP_VERSION, version
    )
    proxy = resolve_proxy(proxy)
    if proxy:
        log(f"downloading yt-dlp {version} via proxy {proxy}")
    else:
        log(f"downloading yt-dlp {version} from {url}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "build_fpk"})
        if proxy:
            opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": proxy, "https": proxy})
            )
            open_url = opener.open
        else:
            open_url = urllib.request.urlopen
        with open_url(req, timeout=120) as resp:
            data = resp.read()
    except OSError as e:
        fail(f"failed to download yt-dlp from {url}: {e}")
    # A valid standalone release is ~3 MB; anything tiny is an error page.
    if len(data) < 1024 * 1024:
        fail(f"downloaded yt-dlp looks invalid ({len(data)} bytes)")
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached.write_bytes(data)
    shutil.copy2(cached, dest)
    log(
        f"yt-dlp {version} -> app/bin/yt-dlp "
        f"({len(data) / 1024 / 1024:.1f} MB, cached at {cached})"
    )


def export_requirements() -> None:
    """Export a pip-compatible requirements.txt from uv.lock into app/.

    Dependencies are not bundled as wheels; cmd/main creates a virtual
    environment with the host Python and runs
    ``pip install -r requirements.txt`` on the host at install/start time.
    """
    uv = shutil.which("uv")
    if not uv:
        fail("uv not found on PATH - install uv to export requirements.txt")
    dest = PACK_DIR / "app" / "requirements.txt"
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        uv, "export",
        "--format", "requirements-txt",
        "--no-emit-project",  # the app runs main.py directly; deps only
        "--no-dev",
        "--no-hashes",
        "--no-annotate",
        "-o", str(dest),
    ]
    log(f"running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0 or not dest.is_file():
        fail(f"uv export failed with exit code {result.returncode}")
    log(f"exported requirements.txt -> app/ ({sum(1 for _ in dest.open())} lines)")


def merge_ui() -> None:
    """Copy the built UI (ui/dist) into app/ui/dist."""
    src = ROOT / "ui" / "dist"
    if not src.is_dir():
        fail(
            "ui/dist not found - run `npm run build` in ui/ first "
            "(or pass --skip-ui if the UI is already in the skeleton)"
        )
    copy_tree(src, PACK_DIR / "app" / "ui" / "dist")
    log("copied ui/dist -> app/ui/dist")


def check_assets() -> None:
    """Sanity-check assets that must be present in the package."""
    required = [
        PACK_DIR / "manifest",
        PACK_DIR / "cmd" / "main",
        PACK_DIR / "app" / "bin" / "yt-dlp",
        PACK_DIR / "app" / "requirements.txt",
        PACK_DIR / "ICON.PNG",
        PACK_DIR / "ICON_256.PNG",
    ]
    missing = [str(p.relative_to(PACK_DIR)) for p in required if not p.exists()]
    if missing:
        fail("missing required assets: " + ", ".join(missing))
    log("assets ok")


def override_version(version: str) -> None:
    """Rewrite the version field in the packaged manifest."""
    manifest = PACK_DIR / "manifest"
    text = manifest.read_text(encoding="utf-8")
    new_text, n = re.subn(
        r"(?m)^version\s*=.*$", f"version          = {version}", text
    )
    if n != 1:
        fail("could not find a single 'version' line in manifest")
    manifest.write_text(new_text, encoding="utf-8")
    log(f"manifest version set to {version}")


def run_fnpack() -> Path:
    """Invoke fnpack to produce the .fpk file."""
    fnpack = shutil.which("fnpack")
    if not fnpack:
        fail("fnpack not found on PATH - install the fnpack CLI first")
    log(f"running: fnpack build -d {PACK_DIR}")
    result = subprocess.run(
        [fnpack, "build", "-d", str(PACK_DIR), "--nosign"], cwd=ROOT
    )
    if result.returncode != 0:
        fail(f"fnpack build failed with exit code {result.returncode}")

    # fnpack writes <appname>.fpk into the current working directory.
    appname = read_appname()
    produced = ROOT / f"{appname}.fpk"
    if not produced.exists():
        candidates = list(BUILD_DIR.rglob("*.fpk"))
        if not candidates:
            fail("fnpack finished but no .fpk file was produced")
        produced = candidates[0]

    # Move the artifact into build/ so the project root stays clean.
    fpk = BUILD_DIR / produced.name
    shutil.move(str(produced), fpk)
    size_mb = fpk.stat().st_size / (1024 * 1024)
    log(f"built {fpk} ({size_mb:.1f} MB)")
    return fpk


def read_appname() -> str:
    """Read the appname field from the packaged manifest."""
    manifest = PACK_DIR / "manifest"
    match = re.search(r"(?m)^appname\s*=\s*(\S+)\s*$", manifest.read_text("utf-8"))
    if not match:
        fail("could not read 'appname' from manifest")
    return match.group(1)


def main() -> None:
    assert __doc__ is not None
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--version", help="override the version in the manifest"
    )
    parser.add_argument(
        "--no-fnpack",
        action="store_true",
        help="only merge sources into the packaging directory",
    )
    parser.add_argument(
        "--skip-ui",
        action="store_true",
        help="skip copying ui/dist (use when UI is unchanged)",
    )
    parser.add_argument(
        "--ytdlp-version",
        default=YTDLP_VERSION,
        help=f"yt-dlp release version to download (default: {YTDLP_VERSION})",
    )
    parser.add_argument(
        "--proxy",
        default=None,
        help="proxy URL for downloads (e.g. http://127.0.0.1:7890); "
        "falls back to ALL_PROXY/HTTPS_PROXY/HTTP_PROXY env vars",
    )
    args = parser.parse_args()

    merge_skeleton()
    merge_python_sources()
    merge_plugins()
    fetch_ytdlp(args.ytdlp_version, args.proxy)
    export_requirements()
    if not args.skip_ui:
        merge_ui()
    check_assets()
    if args.version:
        override_version(args.version)

    if args.no_fnpack:
        log(f"--no-fnpack: packaging directory ready at {PACK_DIR}")
        return

    run_fnpack()


if __name__ == "__main__":
    main()
