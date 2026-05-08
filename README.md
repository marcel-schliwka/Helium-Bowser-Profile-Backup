# helium-backup

Cross-platform backup & restore tool for [Helium Browser](https://heliumgb.com) sessions (Chromium-based).

Supports **macOS**, **Linux**, and **Windows** — no Python installation required when using the pre-built binaries.

---

## Quick start

### Option A — Pre-built binary (no Python needed)

Download the binary for your platform from the [Releases](../../releases) page and run it directly:

```bash
# macOS / Linux
./helium-backup

# Windows
helium-backup.exe
```

### Option B — Run from source (Python 3.8+)

```bash
python3 helium-backup.py
```

---

## What it does

**Export** — backs up your current Helium profile as a compressed `.tar.gz` archive next to the binary/script.  
**Import** — lists available backups, verifies the SHA-256 checksum, and restores the profile to the correct location for your OS.

The current profile is automatically renamed to `.bak_<timestamp>` before any restore.

Cache directories (GPUCache, Code Cache, etc.) are excluded from backups to keep archives small.

---

## Helium profile paths

| OS      | Default path |
|---------|-------------|
| macOS   | `~/Library/Application Support/net.imput.helium` |
| Linux   | `~/.config/net.imput.helium` |
| Windows | `%LOCALAPPDATA%\Helium\User Data` |

Set `HELIUM_SRC=/custom/path` to override auto-detection.

---

## Build from source

Requires Python 3.8+ and `pip`.

```bash
# macOS / Linux
./build.sh

# Windows
build.bat
```

The resulting binary (`helium-backup` / `helium-backup.exe`) is self-contained and needs no Python runtime.

> **Note:** PyInstaller bundles the Python version of the *build machine*. Each platform must build its own binary — a macOS binary won't run on Linux.

---

## License

[MIT](LICENSE)
