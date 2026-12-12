#!/usr/bin/env python3
"""Fix Watch Dogs (2014) at ultra-wide resolutions and center its HUD.

Watch Dogs renders Vert- with a fixed FOV at aspect ratios wider than 16:9,
so a 32:9 screen crops the top and bottom (the "zoomed" look). The game also
has no HUD safe-frame option: the minimap stays at 84% of the full screen
width, outside the centered 16:9 area.

This script installs Lyall's WatchDogsFix ASI plugin (FOV + HUD fixes) and
sets the profile to borderless fullscreen at the current desktop resolution.

Usage:
  python apply.py               # install the fix + configure the profile
  python apply.py --status      # show the current state
  python apply.py --restore     # remove the fix + restore the original profile
  python apply.py --force       # apply while the game is running
  python apply.py --game-dir D:\\Juegos\\Watch_Dogs
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKUP = ROOT / "backup"
CACHE = BACKUP / "WatchDogsFix_0.0.1.zip"
STATE = BACKUP / "fix.json"
PROFILE_BACKUP = BACKUP / "GamerProfile.orig.xml"
PROFILE_PATH_FILE = BACKUP / "profile_path.txt"

FIX_URL = "https://codeberg.org/Lyall/WatchDogsFix/releases/download/0.0.1/WatchDogsFix_0.0.1.zip"
FIX_SHA256 = "00e183498a0ce265875ea58c8f4aa9b8a88038a5e53d401157ad34cc5beb0ce0"
FIX_FILES = ("WatchDogsFix.asi", "WatchDogsFix.ini", "winmm.dll")
EXE = "Watch_Dogs.exe"

WANTED = {
    "WindowMode": "1",       # borderless fullscreen
    "Force16_9": "0",        # widescreen letterbox off
    "ForceWidescreen": "0",
    "WidescreenFOV": "0",    # the ASI plugin fixes the FOV
    "AspectRatio": "0",      # auto
}

INI = """[Skip Intro]
Enabled = true

[Fix FOV]
Enabled = true

[Fix HUD]
Enabled = true
"""


def is_running() -> bool:
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {EXE}", "/NH"],
            capture_output=True, text=True,
        ).stdout.lower()
    except OSError:
        return False
    return EXE.lower() in out


def profile_dir() -> Path:
    return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Documents" / "My Games" / "Watch_Dogs"


def find_profile() -> Path:
    base = profile_dir()
    matches = sorted(base.glob("*/GamerProfile.xml"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not matches:
        raise SystemExit(
            f"Watch Dogs: GamerProfile.xml not found under {base}\n"
            "Launch the game once, then run this script again."
        )
    return matches[0]


def valid_game_dir(path: Path) -> bool:
    return (path / "bin" / EXE).is_file()


def find_game_dir(explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if valid_game_dir(path):
            return path
        raise SystemExit(f"Watch Dogs: {path} does not contain bin\\{EXE}")

    candidates: list[Path] = []
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        drive = Path(f"{letter}:/")
        try:
            if not drive.exists():
                continue
        except OSError:
            continue
        for parent in ("Juegos", "Games", "Ubisoft", "Program Files/Ubisoft", "Program Files (x86)/Ubisoft"):
            for name in ("Watch_Dogs", "Watch Dogs"):
                candidates.append(drive / parent / name)
        for pattern in ("*/Watch_Dogs", "*/*/Watch_Dogs", "*/Watch Dogs", "*/*/Watch Dogs"):
            try:
                candidates.extend(drive.glob(pattern))
            except OSError:
                pass

    seen = set()
    for candidate in candidates:
        key = str(candidate).lower()
        if key in seen:
            continue
        seen.add(key)
        if valid_game_dir(candidate):
            return candidate
    raise SystemExit(
        "Watch Dogs: game folder not found.\n"
        "Pass it explicitly, for example: python apply.py --game-dir \"D:\\Juegos\\Watch_Dogs\""
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_zip() -> Path:
    BACKUP.mkdir(exist_ok=True)
    if CACHE.exists() and sha256(CACHE) == FIX_SHA256:
        return CACHE

    print("Downloading WatchDogsFix 0.0.1 from the official Codeberg release...")
    request = urllib.request.Request(FIX_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=90) as response, tempfile.NamedTemporaryFile(
        delete=False, dir=BACKUP, suffix=".zip"
    ) as tmp:
        shutil.copyfileobj(response, tmp)
        tmp_path = Path(tmp.name)

    if sha256(tmp_path) != FIX_SHA256:
        tmp_path.unlink(missing_ok=True)
        raise SystemExit("Watch Dogs: downloaded archive checksum mismatch; nothing was changed.")

    tmp_path.replace(CACHE)
    return CACHE


def install_fix(game_dir: Path) -> None:
    archive = download_zip()
    bin_dir = game_dir / "bin"
    BACKUP.mkdir(exist_ok=True)
    backup_bin = BACKUP / "bin"
    # On a re-apply the files are already ours: do not overwrite the backup of
    # whatever was in bin\ before the first installation.
    already_installed = STATE.exists()
    if not already_installed:
        backup_bin.mkdir(exist_ok=True)

    with zipfile.ZipFile(archive) as bundle:
        members = {Path(name.replace("\\", "/")).name: name for name in bundle.namelist()}
        missing = [name for name in FIX_FILES if name not in members]
        if missing:
            raise SystemExit(f"Watch Dogs: release archive is missing {', '.join(missing)}")
        for name in FIX_FILES:
            target = bin_dir / name
            if target.exists() and not already_installed:
                saved = backup_bin / name
                if not saved.exists():
                    shutil.copy2(target, saved)
            data = bundle.read(members[name])
            (bin_dir / name).write_bytes(data)

    (bin_dir / "WatchDogsFix.ini").write_text(INI, encoding="utf-8")
    STATE.write_text('{"installed": true}\n', encoding="utf-8")


def remove_fix(game_dir: Path) -> None:
    bin_dir = game_dir / "bin"
    backup_bin = BACKUP / "bin"
    for name in FIX_FILES:
        target = bin_dir / name
        saved = backup_bin / name
        if saved.exists():
            shutil.copy2(saved, target)
            saved.unlink()
        elif target.exists():
            target.unlink()
    if backup_bin.exists() and not any(backup_bin.iterdir()):
        backup_bin.rmdir()
    STATE.unlink(missing_ok=True)


def apply_profile(profile: Path, width: int, height: int) -> dict:
    text = profile.read_text(encoding="utf-8", errors="replace")
    values = dict(WANTED, ResolutionX=str(width), ResolutionY=str(height))
    for key, value in values.items():
        if not re.search(rf'{key}="[^"]*"', text):
            raise SystemExit(f"Watch Dogs: {profile} has no {key} attribute")
        text = re.sub(rf'{key}="[^"]*"', f'{key}="{value}"', text, count=1)
    profile.write_text(text, encoding="utf-8")
    return values


def read_profile(profile: Path) -> dict:
    text = profile.read_text(encoding="utf-8", errors="replace")
    values = {}
    for key in list(WANTED) + ["ResolutionX", "ResolutionY"]:
        match = re.search(rf'{key}="([^"]*)"', text)
        values[key] = match.group(1) if match else None
    return values


def desktop_size() -> tuple[int, int]:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    user32 = ctypes.windll.user32
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def status(game_dir: Path | None, profile: Path) -> None:
    values = read_profile(profile)
    print(f"Profile: {profile}")
    print(f"  Resolution: {values['ResolutionX']}x{values['ResolutionY']}")
    print(f"  WindowMode={values['WindowMode']}  Force16_9={values['Force16_9']}  "
          f"AspectRatio={values['AspectRatio']}  WidescreenFOV={values['WidescreenFOV']}")
    if game_dir is None:
        print("Fix: game folder not found")
        return
    present = [name for name in FIX_FILES if (game_dir / "bin" / name).is_file()]
    print(f"Game: {game_dir}")
    print(f"  Fix files: {', '.join(present) if present else 'not installed'}")
    if (game_dir / "bin" / "WatchDogsFix.ini").is_file():
        enabled = (game_dir / "bin" / "WatchDogsFix.ini").read_text(encoding="utf-8", errors="replace")
        print(f"  Fix FOV enabled: {'Enabled = true' in enabled}")
        print(f"  Fix HUD enabled: {'Enabled = true' in enabled}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status", action="store_true", help="show the current state")
    parser.add_argument("--restore", action="store_true", help="remove the fix and restore the original profile")
    parser.add_argument("--force", action="store_true", help="apply while the game is running")
    parser.add_argument("--game-dir", help="game folder (contains bin\\%s)" % EXE)
    parser.add_argument("--width", type=int, help="render width (default: current desktop width)")
    parser.add_argument("--height", type=int, help="render height (default: current desktop height)")
    args = parser.parse_args()

    game_dir = None
    try:
        game_dir = find_game_dir(args.game_dir)
    except SystemExit as error:
        if args.status:
            print(error)
        elif not args.restore:
            raise

    profile = find_profile()

    if args.status:
        status(game_dir, profile)
        return 0

    if is_running() and not args.force:
        print("Watch Dogs is running. Close it first so the game does not overwrite the profile on exit.")
        return 1

    if args.restore:
        if game_dir is not None:
            remove_fix(game_dir)
            print(f"Watch Dogs: removed the fix from {game_dir / 'bin'}")
        if PROFILE_BACKUP.exists():
            shutil.copy2(PROFILE_BACKUP, profile)
            print(f"Watch Dogs: restored {profile} from {PROFILE_BACKUP.name}")
        else:
            print("Watch Dogs: no profile backup found; profile left unchanged")
        return 0

    if game_dir is None:
        raise SystemExit("Watch Dogs: game folder not found")

    BACKUP.mkdir(exist_ok=True)
    if not PROFILE_BACKUP.exists():
        shutil.copy2(profile, PROFILE_BACKUP)
        PROFILE_PATH_FILE.write_text(str(profile), encoding="utf-8")
        print(f"Watch Dogs: backed up the original profile to {PROFILE_BACKUP}")
    else:
        PROFILE_PATH_FILE.write_text(str(profile), encoding="utf-8")

    install_fix(game_dir)
    width = args.width or desktop_size()[0]
    height = args.height or desktop_size()[1]
    apply_profile(profile, width, height)

    values = read_profile(profile)
    ok = all(values[key] == value for key, value in dict(WANTED, ResolutionX=str(width), ResolutionY=str(height)).items())
    print(f"Watch Dogs: {width}x{height}  WindowMode={values['WindowMode']}  "
          f"Force16_9={values['Force16_9']}  {'OK' if ok else 'ERROR'}")
    print(f"Fix installed in {game_dir / 'bin'}")
    print("Done. Start the game and load a save: FOV is wider and the minimap sits inside the 16:9 box.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
