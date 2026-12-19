#!/usr/bin/env python3
"""Puts the licence texts of what a build contains into a folder, with an
index (README.txt) of each part: its version, licence and source.
docs/licences.md says where each build carries the folder.

usage: scripts/collect-licenses.py PART... --out DIR
       scripts/collect-licenses.py --check-runtime-map MAP

  settings   the settings app (Ounce2NX.nro)
  runtime    the game runtime (o2n-game.nso)
  tools      the prebuilt tools: hacBrewPack, npdmtool, nacptool, uam, ooz
             and the shader translator

Fails when a text is missing. --check-runtime-map fails when the runtime's
link map holds a library this table does not list.
"""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIC = "third_party/licenses/"
BOREALIS = "external/borealis/"
EXTERN = BOREALIS + "library/lib/extern/"
HBP = "external/hacBrewPack-src/"
MBED = "external/mbedtls-src/"
RYU = "third_party/ryujinx-shader/"

# Each part a build contains: (name, version, licence, source, builds,
# {text in the folder: its file}, note). A version "git:DIR" is that
# checkout's commit, "pacman:PKG" devkitPro's package, "newlib" the
# toolchain's newlib.
PARTS = [
    ("Ounce2NX", "git:.", "MIT", "", ("settings", "runtime", "tools"),
     {"Ounce2NX.txt": "LICENSE"}, ""),

    # --- the settings app: borealis and what it carries
    ("borealis", "git:external/borealis", "Apache-2.0", "https://github.com/xfangfang/borealis",
     ("settings",),
     {"borealis.txt": BOREALIS + "LICENSE", "borealis-NOTICE.txt": BOREALIS + "NOTICE"},
     "Its notification manager (GPL-3.0) is not built in: the apps carry their own "
     "(src/borealis_notify, MIT)."),
    ("nanovg (with fontstash)", "borealis's copy", "Zlib", "https://github.com/memononen/nanovg",
     ("settings",), {"nanovg.txt": EXTERN + "nanovg/LICENSE"}, ""),
    ("nanovg-deko3d (renderer and fincs' deko3d framework)", "borealis's copy", "Zlib",
     "https://github.com/Adubbz/nanovg-deko3d", ("settings",),
     {"nanovg-deko3d.txt": LIC + "nanovg-deko3d.txt",
      "nanovg-deko3d-framework.txt": LIC + "nanovg-deko3d-framework.txt"}, ""),
    ("stb_image, stb_truetype", "borealis's copy", "MIT or public domain",
     "https://github.com/nothings/stb", ("settings",), {"stb.txt": LIC + "stb.txt"}, ""),
    ("yoga", "borealis's copy", "MIT", "https://github.com/facebook/yoga", ("settings",),
     {"yoga.txt": EXTERN + "yoga/LICENSE"}, ""),
    ("{fmt}", "borealis's copy", "MIT", "https://github.com/fmtlib/fmt", ("settings",),
     {"fmt.txt": EXTERN + "fmt/LICENSE"}, ""),
    ("tweeny", "borealis's copy", "MIT", "https://github.com/mobius3/tweeny", ("settings",),
     {"tweeny.txt": EXTERN + "tweeny/LICENSE"}, ""),
    ("TinyXML-2", "9.0.0", "Zlib", "https://github.com/leethomason/tinyxml2", ("settings",),
     {"tinyxml2.txt": LIC + "tinyxml2.txt"}, ""),
    ("libretro-common (compat_strl, encoding_utf, features_cpu)", "borealis's copy", "MIT",
     "https://github.com/libretro/libretro-common", ("settings",),
     {"libretro-common.txt": LIC + "libretro-common.txt"}, ""),
    ("glad (generated OpenGL loader)", "0.1.27", "public domain", "https://github.com/Dav1dde/glad",
     ("settings",), {}, "glad's README: its generated code is public domain, WTFPL or CC0."),
    ("Material Icons font", "borealis's copy", "Apache-2.0", "https://github.com/google/material-design-icons",
     ("settings",), {"Material-Icons.txt": BOREALIS + "resources/material/LICENSE.txt"}, ""),
    ("switch-libpulsar", "borealis's copy", "MIT", "https://github.com/p-sam/switch-libpulsar",
     ("settings",), {"libpulsar.txt": EXTERN + "switch-libpulsar/LICENSE.md"}, ""),
    ("GLM", "0.9.9.7 (devkitPro's switch-glm)", "MIT", "https://github.com/g-truc/glm", ("settings",),
     {"glm.txt": LIC + "glm.txt"}, ""),

    # --- devkitPro's libraries, in both Switch programs
    ("libnx", "pacman:libnx", "ISC", "https://github.com/switchbrew/libnx", ("settings", "runtime"),
     {"libnx.txt": LIC + "libnx.txt"}, ""),
    ("deko3d", "pacman:deko3d", "Zlib", "https://github.com/devkitPro/deko3d", ("settings", "runtime"),
     {"deko3d.txt": "third_party/deko3d/LICENSE"},
     "The runtime builds dk_cmdbuf.cpp and maxwell/gpu_3d_zcull.cpp itself, changed by "
     "third_party/deko3d/o2n-deko3d.patch and o2n-deko3d-zcull.patch."),
    ("newlib with devkitPro's libsysbase", "newlib", "BSD-style (see the texts)",
     "https://sourceware.org/newlib/ and https://github.com/devkitPro/buildscripts",
     ("settings", "runtime"),
     {"newlib.txt": LIC + "newlib.txt", "newlib-libgloss.txt": LIC + "newlib-libgloss.txt"},
     "The copyleft parts these texts name are for other targets (linux, sparc, crx, cr16)."),
    ("GCC's runtime libraries (libgcc, libstdc++)", "devkitA64's GCC", "GPL-3.0 with the GCC Runtime Library Exception",
     "https://gcc.gnu.org/", ("settings", "runtime"), {},
     "The exception lets programs built with them carry any licence."),

    # --- the runtime
    ("libvpx (VP8 and VP9 decoders)", "v1.17.0", "BSD-3-Clause, with Google's patent grant",
     "https://chromium.googlesource.com/webm/libvpx", ("runtime",),
     {"libvpx.txt": "third_party/libvpx/LICENSE", "libvpx-PATENTS.txt": "third_party/libvpx/PATENTS",
      "libvpx-AUTHORS.txt": "third_party/libvpx/AUTHORS"}, ""),
    ("AMD FidelityFX Super Resolution 1 (shaders ported to GLSL)", "", "MIT",
     "https://github.com/GPUOpen-Effects/FidelityFX-FSR", ("runtime",),
     {"FSR1.txt": "src/runtime/shaders/LICENSE-FSR1.txt"}, ""),
    ("nxnative (the runtime's video decoder protocol; the shader translator's Ampere decoder "
     "and fixes)", "", "MIT", "",
     ("runtime", "tools"), {"nxnative.txt": RYU + "LICENSE-nxnative.txt"}, ""),

    # --- the prebuilt tools
    ("hacBrewPack", "git:external/hacBrewPack-src", "GPL-2.0", "https://github.com/gayhearts/hacBrewPack",
     ("tools",),
     {"hacBrewPack.txt": HBP + "LICENSE", "hacBrewPack-hactool.txt": HBP + "LICENSES/hactool.LICENSE",
      "hacBrewPack-switch-tools.txt": HBP + "LICENSES/switch-tools.LICENSE",
      "hacBrewPack-ConvertUTF.txt": LIC + "hacBrewPack-ConvertUTF.txt"},
     "Its source: the checkout scripts/build-hacbrewpack.sh builds, external/hacBrewPack-src."),
    ("Mbed TLS (inside hacBrewPack)", "2.16.12", "Apache-2.0 OR GPL-2.0-or-later",
     "https://github.com/Mbed-TLS/mbedtls", ("tools",),
     {"mbedtls.txt": MBED + "LICENSE", "mbedtls-apache-2.0.txt": MBED + "apache-2.0.txt",
      "mbedtls-gpl-2.0.txt": MBED + "gpl-2.0.txt"},
     "hacBrewPack is built against this release, not against the Apache-2.0-only Mbed TLS 2.6.1 "
     "in its own checkout (scripts/build-hacbrewpack.sh)."),
    ("switch-tools (npdmtool, nacptool)", "pacman:switch-tools", "ISC",
     "https://github.com/switchbrew/switch-tools", ("tools",),
     {"switch-tools.txt": LIC + "switch-tools.txt"}, ""),
    ("cJSON (inside npdmtool)", "switch-tools' copy", "MIT", "https://github.com/DaveGamble/cJSON",
     ("tools",), {"cJSON.txt": LIC + "cJSON.txt"}, ""),
    ("uam, with Mesa's code (Ounce2NX's build: tools/shaders/uam/o2n-uam.patch)", "git:external/uam-src",
     "Zlib (uam), MIT (Mesa)", "https://github.com/devkitPro/uam", ("tools",),
     {"uam.txt": "external/uam-src/LICENSE"}, ""),
    ("ooz (Oodle decompressor: Kraken, Mermaid, Selkie, Leviathan, LZNA, Bitknit)",
     "9d588d4884be (ryandrake08's fork of powzix/ooz)", "GPL-3.0-or-later",
     "https://github.com/ryandrake08/ooz", ("tools",),
     {"ooz.txt": "third_party/ooz/COPYING"},
     "Its source, with this project's changes: third_party/ooz. Built as its own program, "
     "external/bin/ooz, which the shader extractor runs."),
    ("Ryujinx shader translator (Ryujinx.Graphics.Shader, Ryujinx.Common, Spv.Generator)",
     "1.3.2, as nxnative 4258c22a carries it", "MIT", "", ("tools",),
     {"Ryujinx.txt": RYU + "LICENSE.txt", "Spv.Generator.txt": RYU + "src/Spv.Generator/LICENSE"}, ""),
    ("SPIR-V headers and grammar (inside Spv.Generator)", "Ryujinx's copy", "Khronos' MIT-style notice",
     "https://github.com/KhronosGroup/SPIRV-Headers", ("tools",),
     {"SPIRV-Khronos.txt": LIC + "SPIRV-Khronos.txt"}, ""),
    ("Gommon", "2.8.1.2", "MIT", "https://github.com/GreemDev/Gommon", ("tools",),
     {"Gommon.txt": LIC + "Gommon.txt"}, ""),
    ("Humanizer", "3.0.10", "MIT", "https://github.com/Humanizr/Humanizer", ("tools",),
     {"Humanizer.txt": LIC + "Humanizer.txt"}, ""),
    ("MessagePack for CLI", "1.0.1", "Apache-2.0", "https://github.com/msgpack/msgpack-cli", ("tools",),
     {"MsgPack-Cli.txt": LIC + "MsgPack-Cli.txt"}, ""),
    (".NET runtime (inside the shader translator)", "the .NET 10 runtime", "MIT, and the notices of its parts",
     "https://github.com/dotnet/runtime", ("tools",),
     {"dotnet.txt": "external/xlate/licenses/dotnet-LICENSE.txt",
      "dotnet-ThirdPartyNotices.txt": "external/xlate/licenses/dotnet-ThirdPartyNotices.txt"}, ""),

]

BUILDS = ("settings", "runtime", "tools")

# The libraries the runtime links (app/build/game/o2n-game.map): each one a
# part above.
RUNTIME_LIBS = {
    "libo2nvpx.a": "libvpx", "libdeko3d.a": "deko3d", "libnx.a": "libnx",
    "libg.a": "newlib", "libc.a": "newlib", "libm.a": "newlib", "libsysbase.a": "newlib",
    "libgcc.a": "GCC", "libstdc++.a": "GCC", "libsupc++.a": "GCC",
}


# The translator's files (external/xlate): its own and its packages' (parts
# above), and .NET's, which dotnet-ThirdPartyNotices.txt covers.
XLATE_OWN = {"o2n_xlate", "o2n_xlate.exe", "o2n_xlate.dll", "o2n_xlate.deps.json",
             "o2n_xlate.runtimeconfig.json", "Ryujinx.Graphics.Shader.dll", "Ryujinx.Common.dll",
             "Spv.Generator.dll", "Gommon.dll", "Humanizer.dll", "Humanizer.resources.dll",
             "MsgPack.dll", "dotnet-LICENSE.txt", "dotnet-ThirdPartyNotices.txt"}
XLATE_DOTNET = re.compile(r"^(lib)?(System\.|Microsoft\.|mscorlib\.|netstandard\.|WindowsBase\.|"
                          r"coreclr\.|clrjit\.|clrgc|hostfxr\.|hostpolicy\.|mscordaccore|mscordbi\.|"
                          r"createdump)")


# Texts in third_party/licenses cut from lines of a file the build has
# (third_party/licenses/README.md): they must still be those lines wherever
# that file is there, since a new pin can move or change them. A list: the
# same lines in each of several files.
EXTRACTS = {
    "libretro-common.txt": (EXTERN + "libretro-common/compat/compat_strl.c", 1, 21),
    "stb.txt": (BOREALIS + "library/include/borealis/extern/nanovg/stb_image.h", 7945, 7984),
    "hacBrewPack-ConvertUTF.txt": (HBP + "src/ConvertUTF.c", 1, 21),
    "SPIRV-Khronos.txt": (RYU + "src/Spv.Generator/spirv.cs", 1, 23),
}


def die(msg):
    sys.exit("collect-licenses: " + msg)


def check_extracts():
    """The texts of EXTRACTS whose file is there; their names."""
    checked = []
    for name, where in EXTRACTS.items():
        seen = False
        for src, first, last in where if isinstance(where, list) else [where]:
            full = os.path.join(ROOT, *src.split("/"))
            if not os.path.isfile(full):
                continue
            with open(full, "rb") as f:
                lines = f.read().splitlines(keepends=True)
            with open(os.path.join(ROOT, *LIC.split("/"), name), "rb") as f:
                text = f.read()
            if b"".join(lines[first - 1:last]) != text:
                die("third_party/licenses/%s is no longer lines %d-%d of %s: copy them again"
                    % (name, first, last, src))
            seen = True
        if seen:
            checked.append(name)
    return checked


def check_xlate():
    unknown = []
    for _, _, names in os.walk(os.path.join(ROOT, "external", "xlate")):
        unknown += [n for n in names if n not in XLATE_OWN and not XLATE_DOTNET.match(n)
                    and n != ".o2n-stamp" and not n.endswith(".pdb")]
    if unknown:
        die("the shader translator carries %s, which this table does not list"
            % ", ".join(sorted(set(unknown))[:8]))


def run(argv):
    try:
        return subprocess.run(argv, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def version(v):
    if v.startswith("git:"):
        c = run(["git", "-C", os.path.join(ROOT, v[4:]), "rev-parse", "HEAD"])
        return "commit " + c[:12] if c else "its checkout"
    if v.startswith("pacman:"):
        for pm in ("dkp-pacman", "pacman"):
            out = run([pm, "-Q", v[7:]])
            if out:
                return out.split()[-1] + " (devkitPro)"
        return "devkitPro's"
    if v == "newlib":
        h = os.path.join(os.environ.get("DEVKITPRO", "/opt/devkitpro"),
                         "devkitA64", "aarch64-none-elf", "include", "_newlib_version.h")
        try:
            m = re.search(r'_NEWLIB_VERSION\s+"([^"]+)"', open(h).read())
        except OSError:
            m = None
        return (m.group(1) if m else "devkitA64's") + " (devkitA64)"
    return v


def collect(builds, outdir):
    check_extracts()
    if "tools" in builds:
        check_xlate()
    parts = [p for p in PARTS if set(p[4]) & set(builds)]
    os.makedirs(outdir, exist_ok=True)
    index = ["The licences of what this build of Ounce2NX contains (" + ", ".join(builds) + ").",
             "Each text named here is in this folder.", ""]
    for name, ver, lic, url, _, texts, note in parts:
        for dst, src in texts.items():
            path = os.path.join(outdir, *dst.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            full = os.path.join(ROOT, *src.split("/"))
            if not os.path.isfile(full):
                die("%s: %s is missing" % (name, src))
            shutil.copyfile(full, path)
        index.append(name)
        line = "  " + ", ".join(x for x in (version(ver), lic) if x)
        index.append(line)
        if url:
            index.append("  " + url)
        if texts:
            index.append("  " + ", ".join(texts))
        if note:
            index.append("  " + note)
        index.append("")
    with open(os.path.join(outdir, "README.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(index))


def check_runtime_map(path):
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError as e:
        die("%s cannot be read (%s)" % (path, e))
    libs = {os.path.basename(m) for m in re.findall(r"(\S+\.a)\(", text)}
    unknown = sorted(libs - set(RUNTIME_LIBS))
    if unknown:
        die("the runtime links %s, which scripts/collect-licenses.py does not list" % ", ".join(unknown))
    print("collect-licenses: the runtime links " + ", ".join(sorted(libs)))


def main(argv):
    if argv[:1] == ["--check-runtime-map"] and len(argv) == 2:
        check_runtime_map(argv[1])
        return
    builds, outdir = [], None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--out" and i + 1 < len(argv):
            outdir = argv[i + 1]
            i += 2
        elif a in BUILDS:
            builds.append(a)
            i += 1
        else:
            sys.exit(__doc__)
    if not builds or not outdir:
        sys.exit(__doc__)
    collect(builds, outdir)


if __name__ == "__main__":
    main(sys.argv[1:])
