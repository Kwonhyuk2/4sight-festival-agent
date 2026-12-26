import os
import platform
from pathlib import Path
from typing import Mapping, Optional


def get_data_dir(
    system: Optional[str] = None,
    home: Optional[Path] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> Path:
    """Return a writable per-user data directory on Windows, macOS, or Linux."""
    env = dict(os.environ if environ is None else environ)
    if env.get("FOURSIGHT_DATA_DIR"):
        return Path(env["FOURSIGHT_DATA_DIR"]).expanduser()

    current_system = system or platform.system()
    user_home = Path.home() if home is None else Path(home)
    if current_system == "Windows":
        base = Path(env.get("APPDATA", user_home / "AppData" / "Roaming"))
    elif current_system == "Darwin":
        base = user_home / "Library" / "Application Support"
    else:
        base = Path(env.get("XDG_DATA_HOME", user_home / ".local" / "share"))
    return base / "4Sight"


def package_root() -> Path:
    return Path(__file__).resolve().parent


def web_index_path() -> Path:
    packaged = package_root() / "resources" / "web" / "index.html"
    if packaged.exists():
        return packaged
    return package_root().parent / "web" / "index.html"


def default_input_path() -> Path:
    packaged = package_root() / "resources" / "data" / "demo_input.json"
    if packaged.exists():
        return packaged
    return package_root().parent / "data" / "demo_input.json"


def team_role_map_path() -> Path:
    return package_root().parent / "presentations" / "4Sight_팀_역할분담도.html"


def team_role_map_pdf_path() -> Path:
    return package_root().parent / "presentations" / "4Sight_팀_역할분담도.pdf"
