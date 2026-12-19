import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def add_tool_paths() -> None:
    for sub in ("scripts", "tools/host", "tools/shaders"):
        path = str(REPO / sub)
        if path not in sys.path:
            sys.path.insert(0, path)


def make_tool_dir(dest: Path, names: list[str]) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    for name in names:
        found = shutil.which(name)
        if found is None:
            raise FileNotFoundError(name)
        (dest / name).symlink_to(found)
    return dest
