#!/usr/bin/env python3
"""
helium-backup.py
Cross-platform Backup & Restore für den Helium Browser (Chromium-basiert).
Unterstützte Betriebssysteme: macOS, Linux, Windows

Nutzung:
  python3 helium-backup.py          # Interaktiver Modus
  HELIUM_SRC=/pfad python3 helium-backup.py  # Quellpfad überschreiben
"""

import os
import sys
import platform
import tarfile
import hashlib
import shutil
import subprocess
import datetime
import glob
from pathlib import Path
from typing import Dict, List, Optional

# ---------------------------------------------------------------------------
# Farben (ANSI – auf Windows nur aktiv, wenn VT100 unterstützt wird)
# ---------------------------------------------------------------------------

def _supports_color() -> bool:
    if platform.system() == "Windows":
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
            return True
        except Exception:
            return False
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


_COLOR = _supports_color()

def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _COLOR else text

def log(msg: str)  -> None: print(_c("1;34", "[helium-backup]") + f" {msg}")
def warn(msg: str) -> None: print(_c("1;33", "[warnung]")       + f" {msg}", file=sys.stderr)
def err(msg: str)  -> None: print(_c("1;31", "[fehler]")        + f" {msg}", file=sys.stderr)
def ok(msg: str)   -> None: print(_c("1;32", "[ok]")            + f" {msg}")

def sep() -> None:
    width = shutil.get_terminal_size((72, 20)).columns
    print(_c("90", "─" * min(width, 72)))


# ---------------------------------------------------------------------------
# Betriebssystem-Erkennung & Profil-Pfade
# ---------------------------------------------------------------------------

OS_WINDOWS = "Windows"
OS_MACOS   = "macOS"
OS_LINUX   = "Linux"

CANDIDATE_PATHS: Dict[str, List[Path]] = {
    OS_MACOS: [
        Path.home() / "Library" / "Application Support" / "net.imput.helium",
        Path.home() / "Library" / "Application Support" / "Helium",
        Path.home() / "Library" / "Application Support" / "Helium Browser",
        Path.home() / "Library" / "Application Support" / "io.helium.Helium",
    ],
    OS_LINUX: [
        Path.home() / ".config" / "net.imput.helium",
        Path.home() / ".config" / "helium",
        Path.home() / ".config" / "Helium",
        Path.home() / ".config" / "Helium Browser",
        Path.home() / ".local" / "share" / "helium",
        Path.home() / ".local" / "share" / "Helium",
    ],
    OS_WINDOWS: [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Helium" / "User Data",
        Path(os.environ.get("LOCALAPPDATA", "")) / "net.imput.helium" / "User Data",
        Path(os.environ.get("APPDATA", ""))      / "Helium",
        Path(os.environ.get("APPDATA", ""))      / "net.imput.helium",
    ],
}

def detect_os() -> Optional[str]:
    system = platform.system()
    if system == "Darwin":
        return OS_MACOS
    if system == "Linux":
        return OS_LINUX
    if system == "Windows":
        return OS_WINDOWS
    return None

def select_os() -> str:
    detected = detect_os()
    if detected:
        log(f"Betriebssystem automatisch erkannt: {_c('1', detected)}")
        antwort = input("  Stimmt das? [J/n] ").strip().lower()
        if antwort in ("", "j", "y", "ja", "yes"):
            return detected

    print()
    print("Bitte Betriebssystem wählen:")
    choices = [OS_MACOS, OS_LINUX, OS_WINDOWS]
    for i, name in enumerate(choices, 1):
        print(f"  [{i}] {name}")
    while True:
        raw = input("  Auswahl (1-3): ").strip()
        if raw in ("1", "2", "3"):
            return choices[int(raw) - 1]
        warn("Ungültige Eingabe – bitte 1, 2 oder 3 eingeben.")


# ---------------------------------------------------------------------------
# Helium-Profilverzeichnis finden
# ---------------------------------------------------------------------------

def find_helium_src(os_name: str) -> Optional[Path]:
    env_override = os.environ.get("HELIUM_SRC", "").strip()
    if env_override:
        p = Path(env_override)
        if p.is_dir():
            return p
        err(f"HELIUM_SRC gesetzt, aber Verzeichnis existiert nicht: {p}")
        return None

    for candidate in CANDIDATE_PATHS.get(os_name, []):
        if candidate.is_dir():
            return candidate
    return None


# ---------------------------------------------------------------------------
# Helium läuft?
# ---------------------------------------------------------------------------

def helium_running() -> bool:
    try:
        if platform.system() == "Windows":
            result = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq helium.exe"],
                capture_output=True, text=True
            )
            return "helium.exe" in result.stdout.lower()
        else:
            result = subprocess.run(
                ["pgrep", "-i", "-f", "Helium"],
                capture_output=True
            )
            return result.returncode == 0
    except FileNotFoundError:
        return False


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def human_size(path: Path) -> str:
    total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    for unit in ("B", "KB", "MB", "GB"):
        if total < 1024:
            return f"{total:.1f} {unit}"
        total /= 1024
    return f"{total:.1f} TB"

def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

EXCLUDE_DIRS = {
    "Cache", "Code Cache", "GPUCache", "ShaderCache",
    "GrShaderCache", "CacheStorage", "Crashpad", "component_crx_cache",
}

def _should_exclude(member_name: str) -> bool:
    parts = Path(member_name).parts
    return any(p in EXCLUDE_DIRS for p in parts)

def ask_confirm(prompt: str, default_yes: bool = False) -> bool:
    hint = "[J/n]" if default_yes else "[j/N]"
    antwort = input(f"{prompt} {hint} ").strip().lower()
    if default_yes:
        return antwort not in ("n", "nein", "no")
    return antwort in ("j", "y", "ja", "yes")


# ---------------------------------------------------------------------------
# Export (Backup)
# ---------------------------------------------------------------------------

def do_export(src: Path, script_dir: Path) -> None:
    sep()
    log(f"Quelle: {src}  ({human_size(src)})")

    if helium_running():
        warn("Helium scheint gerade zu laufen.")
        warn("Geöffnete Datenbanken (Cookies, History …) können inkonsistent sein.")
        if not ask_confirm("Trotzdem exportieren?", default_yes=False):
            log("Abbruch.")
            return

    timestamp     = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    hostname      = platform.node().split(".")[0].replace(" ", "-") or "host"
    archive_name  = f"helium-backup_{hostname}_{timestamp}.tar.gz"
    archive_path  = script_dir / archive_name
    tmp_path      = archive_path.with_suffix(".partial")

    log(f"Schreibe Archiv: {archive_path}")

    with tarfile.open(tmp_path, "w:gz") as tar:
        for item in src.rglob("*"):
            rel = item.relative_to(src.parent)
            if _should_exclude(str(rel)):
                continue
            try:
                tar.add(item, arcname=str(rel))
            except (PermissionError, OSError) as exc:
                warn(f"Übersprungen ({exc}): {item}")

    tmp_path.rename(archive_path)

    digest = sha256_of(archive_path)
    checksum_path = archive_path.with_suffix(".gz.sha256")
    checksum_path.write_text(f"{digest}  {archive_name}\n", encoding="utf-8")

    sep()
    ok(f"Archiv erstellt : {archive_path}")
    ok(f"Größe           : {human_size(archive_path)}")
    ok(f"SHA-256         : {digest}")
    ok(f"Prüfsumme       : {checksum_path}")


# ---------------------------------------------------------------------------
# Import (Wiederherstellen)
# ---------------------------------------------------------------------------

def find_latest_archive(script_dir: Path) -> Optional[Path]:
    archives = sorted(
        script_dir.glob("helium-backup_*.tar.gz"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return archives[0] if archives else None

def verify_checksum(archive: Path) -> bool:
    checksum_file = archive.with_suffix(".gz.sha256")
    if not checksum_file.exists():
        warn("Keine Prüfsummen-Datei gefunden – Verifikation übersprungen.")
        return True
    expected = checksum_file.read_text(encoding="utf-8").split()[0]
    actual   = sha256_of(archive)
    if expected == actual:
        ok("SHA-256-Prüfsumme stimmt überein.")
        return True
    err(f"SHA-256-FEHLER!\n  Erwartet: {expected}\n  Gefunden: {actual}")
    return False

def list_archives(script_dir: Path) -> list[Path]:
    return sorted(
        script_dir.glob("helium-backup_*.tar.gz"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )

def choose_archive(script_dir: Path) -> Optional[Path]:
    archives = list_archives(script_dir)
    if not archives:
        err(f"Keine Backup-Archive in {script_dir} gefunden.")
        return None

    print()
    print("Verfügbare Backups:")
    for i, arc in enumerate(archives, 1):
        mtime = datetime.datetime.fromtimestamp(arc.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        size  = human_size(arc)
        print(f"  [{i}] {arc.name}  —  {mtime}  ({size})")

    if len(archives) == 1:
        if ask_confirm(f"\nDieses Backup verwenden?", default_yes=True):
            return archives[0]
        return None

    while True:
        raw = input(f"  Auswahl (1-{len(archives)}): ").strip()
        if raw.isdigit() and 1 <= int(raw) <= len(archives):
            return archives[int(raw) - 1]
        warn("Ungültige Eingabe.")

def do_import(os_name: str, script_dir: Path) -> None:
    sep()
    archive = choose_archive(script_dir)
    if archive is None:
        return

    if not verify_checksum(archive):
        if not ask_confirm("Archiv ist möglicherweise beschädigt. Trotzdem importieren?"):
            log("Abbruch.")
            return

    # Zielpfad ermitteln
    candidates = CANDIDATE_PATHS.get(os_name, [])
    dest_parent: Path | None = None

    # Bestehenden Pfad bevorzugen
    for c in candidates:
        if c.is_dir():
            dest_parent = c.parent
            dest_name   = c.name
            break

    if dest_parent is None:
        # Keiner existiert → ersten Kandidaten nehmen
        if not candidates:
            err("Keine Zielpfade für dieses Betriebssystem bekannt.")
            return
        dest_parent = candidates[0].parent
        dest_name   = candidates[0].name

    dest_path = dest_parent / dest_name

    log(f"Archiv : {archive.name}")
    log(f"Ziel   : {dest_path}")

    if helium_running():
        warn("Helium scheint zu laufen – bitte zuerst beenden!")
        if not ask_confirm("Trotzdem importieren?", default_yes=False):
            log("Abbruch.")
            return

    # Backup des aktuellen Profils anlegen, falls vorhanden
    if dest_path.exists():
        backup_old = dest_path.with_name(dest_name + ".bak_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
        warn(f"Vorhandenes Profil wird gesichert nach: {backup_old}")
        if not ask_confirm("Aktuelles Profil umbenennen und dann überschreiben?", default_yes=True):
            log("Abbruch.")
            return
        dest_path.rename(backup_old)

    dest_parent.mkdir(parents=True, exist_ok=True)

    log("Entpacke Archiv …")
    with tarfile.open(archive, "r:gz") as tar:
        # Sicherheitscheck: keine absoluten Pfade oder ".." im Archiv
        for member in tar.getmembers():
            member_path = Path(member.name)
            if member_path.is_absolute() or ".." in member_path.parts:
                err(f"Unsicherer Pfad im Archiv: {member.name} – Abbruch.")
                return
        tar.extractall(path=dest_parent)

    sep()
    ok(f"Profil erfolgreich wiederhergestellt nach: {dest_path}")
    ok("Helium kann jetzt gestartet werden.")


# ---------------------------------------------------------------------------
# Hauptmenü
# ---------------------------------------------------------------------------

def select_mode() -> str:
    print()
    print("Was soll gemacht werden?")
    print("  [1] Exportieren  – aktuelles Helium-Profil sichern")
    print("  [2] Importieren  – gesichertes Profil wiederherstellen")
    while True:
        raw = input("  Auswahl (1/2): ").strip()
        if raw == "1":
            return "export"
        if raw == "2":
            return "import"
        warn("Bitte 1 oder 2 eingeben.")


def main() -> None:
    # Im PyInstaller-Frozen-Modus zeigt __file__ auf das Temp-Verzeichnis.
    # sys.executable ist dann die echte Binärdatei; im normalen Modus nutzen wir __file__.
    if getattr(sys, "frozen", False):
        script_dir = Path(sys.executable).parent.resolve()
    else:
        script_dir = Path(__file__).parent.resolve()

    sep()
    print(_c("1;36", "  Helium Browser Backup & Restore"))
    print(_c("90",   f"  Skriptverzeichnis: {script_dir}"))
    sep()
    print()

    # 1. Betriebssystem
    os_name = select_os()
    print()

    # 2. Modus
    mode = select_mode()
    print()

    if mode == "export":
        # Quellpfad suchen
        src = find_helium_src(os_name)
        if src is None:
            err("Helium-Profilverzeichnis nicht gefunden.")
            err("Geprüfte Pfade:")
            for p in CANDIDATE_PATHS.get(os_name, []):
                err(f"  - {p}")
            err("Tipp: Umgebungsvariable HELIUM_SRC=/pfad/zum/profil setzen.")
            # Manuell eingeben
            manual = input("Pfad manuell eingeben (oder Enter zum Abbrechen): ").strip()
            if not manual:
                sys.exit(1)
            src = Path(manual)
            if not src.is_dir():
                err(f"Verzeichnis existiert nicht: {src}")
                sys.exit(1)
        do_export(src, script_dir)

    else:  # import
        do_import(os_name, script_dir)

    print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        log("Abgebrochen.")
        sys.exit(0)
