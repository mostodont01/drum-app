"""Where things live. DRUMAPP_LIBRARY and DRUMAPP_DATA override the defaults."""
import os
from pathlib import Path


def library_dir():
    return Path(os.environ.get("DRUMAPP_LIBRARY") or Path.home() / "drum-library")


def data_dir():
    base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(os.environ.get("DRUMAPP_DATA") or Path(base, "drumapp"))


def index_path():
    return data_dir() / "index.db"


def state_path():
    return data_dir() / "state.db"
