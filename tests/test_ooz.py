import hashlib
import importlib.util
import re
import shutil
import subprocess
import sys
import unittest

from tests.paths import OOZ, OOZ_TESTDATA, REPO, SILESIA_XML_SHA256, SILESIA_XML_SIZE

X86_SIMD_HEADERS = re.compile(r"\b(emm|xmm|pmm|tmm|smm|imm)intrin\.h\b")


def host_cxx_is_clang() -> bool:
    cxx = shutil.which("c++")
    if cxx is None:
        return False
    out = subprocess.run([cxx, "--version"], capture_output=True, text=True, timeout=30)
    return "clang" in out.stdout


def load_collect_licenses():
    spec = importlib.util.spec_from_file_location(
        "collect_licenses", REPO / "scripts" / "collect-licenses.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class OozTest(unittest.TestCase):
    def test_sources_include_no_x86_simd_header(self):
        sources = sorted((REPO / "third_party" / "ooz").glob("*.cpp"))
        sources += sorted((REPO / "third_party" / "ooz").glob("*.h"))
        self.assertTrue(sources)
        for path in sources:
            with self.subTest(source=path.name):
                text = path.read_text(encoding="utf-8", errors="replace")
                self.assertIsNone(X86_SIMD_HEADERS.search(text), path.name)

    @unittest.skipUnless(
        sys.platform == "darwin" and host_cxx_is_clang(), "needs clang on macOS for x86_64"
    )
    def test_sources_compile_for_x86_64_with_clang(self):
        for path in sorted((REPO / "third_party" / "ooz").glob("*.cpp")):
            with self.subTest(source=path.name):
                out = subprocess.run(
                    ["c++", "-target", "x86_64-apple-macos11", "-fsyntax-only", str(path)],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                self.assertEqual(out.returncode, 0, out.stderr)

    def test_decompresses_silesia_xml(self):
        for name in ("xml.mermaid", "xml.selkie"):
            with self.subTest(file=name):
                self.assertTrue(OOZ.exists(), "run make ooz")
                out = subprocess.run(
                    [str(OOZ), "-c", "-q", str(OOZ_TESTDATA / name)],
                    capture_output=True,
                    timeout=60,
                )
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertEqual(len(out.stdout), SILESIA_XML_SIZE)
                self.assertEqual(hashlib.sha256(out.stdout).hexdigest(), SILESIA_XML_SHA256)

    def test_collect_licenses_lists_ooz(self):
        parts = [p for p in load_collect_licenses().PARTS if p[0].startswith("ooz")]
        self.assertEqual(len(parts), 1)
        part = parts[0]
        self.assertIn("tools", part[4])
        self.assertEqual(part[2], "GPL-3.0-or-later")
        for text in part[5].values():
            self.assertTrue((REPO / text).is_file(), text)


if __name__ == "__main__":
    unittest.main()
