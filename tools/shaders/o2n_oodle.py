import os
import struct
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OOZ = os.path.join(ROOT, "external", "bin", "ooz")
MAX_SIZE = 1 << 30
TIMEOUT = 120


class OodleError(Exception):
    pass


def decompress(data: bytes, size: int, ooz: str = OOZ) -> bytes:
    if size < 0 or size > MAX_SIZE:
        raise OodleError("size %d is outside ooz's range (0 to 1 GiB)" % size)
    if size == 0:
        return b""
    if not (os.path.isfile(ooz) and os.access(ooz, os.X_OK)):
        raise OodleError("ooz not found at %s: run make ooz" % ooz)
    try:
        with tempfile.TemporaryDirectory(prefix="o2n-ooz-") as tmp:
            path = os.path.join(tmp, "block.ooz")
            with open(path, "wb") as f:
                f.write(struct.pack("<Q", size))
                f.write(data)
            out = subprocess.run([ooz, "-c", "-q", path], capture_output=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        raise OodleError("ooz timed out after %s s" % TIMEOUT) from None
    except OSError as e:
        raise OodleError("cannot run ooz at %s: %s" % (ooz, e)) from None
    if out.returncode != 0:
        message = out.stderr.decode("utf-8", errors="replace").strip()
        raise OodleError("ooz failed (exit %d): %s" % (out.returncode, message))
    if len(out.stdout) != size:
        raise OodleError("ooz returned %d bytes, expected %d" % (len(out.stdout), size))
    return out.stdout
