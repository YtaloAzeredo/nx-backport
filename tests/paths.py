import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OOZ = REPO / "external/bin/ooz"
OOZ_TESTDATA = REPO / "third_party/ooz/testdata"
SILESIA_XML_SIZE = 5345280
SILESIA_XML_SHA256 = "0e82e54e695c1938e4193448022543845b33020c8be6bf3bf3ead2224903e08c"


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
