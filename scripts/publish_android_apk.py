"""Publish the latest built Android APK to web/downloads, Desktop, handover folder, and backend/app_release.json."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP_LIGHTBUILD = ROOT / "app" / "app" / "lightbuild.yaml"
APK_SRC = ROOT / "app" / "app" / "build" / "app-debug.apk"
META_PATH = ROOT / "backend" / "app_release.json"
DL_DIR = ROOT / "web" / "downloads"
DESKTOP = pathlib.Path.home() / "Desktop"
HANDOVER_APK_DIR = DESKTOP / "GOI_BAN_GIAO_DO_AN_20261214" / "07_APK"


def read_version() -> tuple[int, str]:
    txt = APP_LIGHTBUILD.read_text(encoding="utf-8")
    m_code = re.search(r"versionCode:\s*(\d+)", txt)
    m_name = re.search(r'versionName:\s*"([^"]+)"', txt)
    code = int(m_code.group(1)) if m_code else 1
    name = m_name.group(1) if m_name else "1.0"
    return code, name


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--notes", default="", help="Release notes in Vietnamese")
    parser.add_argument("--force", action="store_true", help="Mark release as force_update=true")
    args = parser.parse_args()

    if not APK_SRC.is_file():
        raise SystemExit(f"Missing APK: {APK_SRC}. Run lightbuild build app first.")

    version_code, version_name = read_version()
    size_bytes = APK_SRC.stat().st_size
    digest = sha256_file(APK_SRC)

    DL_DIR.mkdir(parents=True, exist_ok=True)
    latest_apk = DL_DIR / "SmartHomeVoiceAI-latest.apk"
    named_apk = DL_DIR / f"SmartHomeVoiceAI-v{version_name}-b{version_code}.apk"
    shutil.copy2(APK_SRC, latest_apk)
    shutil.copy2(APK_SRC, named_apk)

    # Keep existing Desktop & handover APK copies synchronized
    shutil.copy2(APK_SRC, DESKTOP / "SmartHomeVoiceAI-latest.apk")
    shutil.copy2(APK_SRC, DESKTOP / "SmartHomeVoiceAI-app-sync-20261218-debug.apk")
    if HANDOVER_APK_DIR.exists():
        shutil.copy2(APK_SRC, HANDOVER_APK_DIR / f"SmartHomeVoiceAI-v{version_name}-b{version_code}.apk")
        shutil.copy2(APK_SRC, HANDOVER_APK_DIR / "SmartHomeVoiceAI-app-sync-20261218-debug.apk")

    now_iso = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    meta = {
        "version_code": version_code,
        "version_name": version_name,
        "apk_filename": "SmartHomeVoiceAI-latest.apk",
        "download_path": "/static/downloads/SmartHomeVoiceAI-latest.apk",
        "sha256": digest,
        "size_bytes": size_bytes,
        "min_supported_version_code": 1,
        "force_update": bool(args.force),
        "released_at": now_iso,
        "notes": args.notes.strip() or "Dong bo bo icon & favicon moi, them tu dong kiem tra va cap nhat ung dung ngay trong app.",
    }
    META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(meta, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
