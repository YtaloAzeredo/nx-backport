# Licences

Ounce2NX is MIT ([LICENSE](../LICENSE)). Its builds contain parts made by
others, under their own licences.

## Where the texts are

Every build carries the licence texts of what it contains, with a
`README.txt` index (made by `scripts/collect-licenses.py`):

| Build | Licence texts |
|---|---|
| The settings app (`Ounce2NX.nro`) | `romfs:/licenses/` inside the NRO |
| The tools (built on your computer, not distributed) | `scripts/collect-licenses.py tools --out <folder>` writes them after a self-contained translator build (`O2N_XLATE_SELF_CONTAINED=1 make shader-tools`, Linux only for now) |

Texts that no fetched source carries as a file of its own are in
[`third_party/licenses/`](../third_party/licenses/README.md).

## What the builds contain

- The runtime: libnx (ISC), newlib (BSD-style), deko3d (zlib), libgcc (GCC
  Runtime Library Exception), libvpx (BSD-3-Clause), the FSR 1 shaders (MIT)
  and nxnative's decoder protocol (MIT).
- The settings app: libnx, newlib, deko3d, libstdc++ and borealis
  (Apache-2.0) with the libraries it carries (nanovg, yoga, {fmt}, tweeny,
  TinyXML-2, GLM, stb and others).
- The tools: hacBrewPack (GPL-2.0) with Mbed TLS 2.16.12, npdmtool and
  nacptool (ISC), uam (zlib) with Mesa code (MIT), ooz (GPL-3.0-or-later), and
  the shader translator (Ryujinx's library and nxnative's additions, MIT) with
  the .NET runtime (MIT).

## Source that goes with them

- hacBrewPack (GPL-2.0): `scripts/build-hacbrewpack.sh` fetches its source
  at a fixed commit and the Mbed TLS archive into `external/`. No binary of
  it is distributed.
- ooz (GPL-3.0-or-later): `third_party/ooz`, with this project's changes
  listed in its [README](../third_party/ooz/README.md). It is built as its own
  program, `external/bin/ooz`, which the shader extractor runs; nothing else
  links it.
- This project: this repository.

## Choices made

- borealis's notification manager is GPL-3.0. The settings app does not
  build it: it uses its own (`src/borealis_notify/`, MIT).
- hacBrewPack is GPL-2.0, which the Apache-2.0 Mbed TLS in its checkout
  cannot be combined with. It is built against Mbed TLS 2.16.12 instead,
  used under the GPL-2.0-or-later.
