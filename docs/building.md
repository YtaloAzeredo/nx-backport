# Building

## Prerequisites

- macOS on Apple silicon (arm64) or Linux x86-64. Linux is not tested by
  this project.
- [devkitPro](https://devkitpro.org/) at `/opt/devkitpro` with devkitA64,
  libnx, deko3d, uam, switch-glm and switch-tools.
- `make`, `git`, `patch`, `curl`, `sha256sum` or `shasum`, Python 3.10 or
  newer (with `venv`), a C and C++ compiler, `cmake` and `ninja`. When
  `python3` is older, `source scripts/env.sh` picks the newest `python3.N`
  on the PATH.
- For the shader tools: `bison` 3 or newer (on macOS, `brew install bison`),
  `flex` and the .NET 10 SDK. meson and mako are installed into
  `external/build-venv` from `tools/shaders/build-requirements.txt`.
- For `make game`: your own console's keyset.

## First setup

```bash
./scripts/bootstrap.sh
source scripts/env.sh
```

`bootstrap.sh` checks the toolchain, writes `.env` from `.env.example`,
builds hacBrewPack and fetches borealis into `external/`, and builds the
runtime and the settings app. Install the shader tools' prerequisites
first: the runtime's upscalers are compiled with Ounce2NX's uam, and
without it they stay off. Then edit `.env`:

| Variable | Meaning |
|---|---|
| `O2N_KEYS` | your keyset (default `~/.switch/prod.keys`) |
| `O2N_VIA` | how `sdftp.py` reaches the SD card: `ftp` (default), `usb` (Linux only) or a card folder |
| `O2N_FTP_HOST`, `O2N_FTP_PORT`, `O2N_FTP_USER`, `O2N_FTP_PASS` | the console's FTP server |
| `O2N_OUTPUT` | a folder for titles, outside the checkout |

## Build targets

| Command | Result |
|---|---|
| `make` | `build/o2n-game.nso` (the runtime) and `build/Ounce2NX.nro` (the settings app). The runtime's log names it by its build ID, so titles need building again only when its code changed |
| `make shader-tools` | ooz, uam with Ounce2NX's patch, the shader translator and the extractor's Python, under `external/` |
| `make ooz` | the Oodle decompressor, `external/bin/ooz`, built from `third_party/ooz` with the system's C++ compiler (`make shader-tools` and `make test` build it too) |
| `make game PROFILE=games/<folder>` | one game's title, `build/games/<Name>.nsp` |
| `make check-cave` | checks that a profile's cave code (`games/*/asm`) matches its patch files |
| `make check-public` | checks the tree for keys, game files and local paths |
| `make dev-tools` | ruff in `external/dev-venv` (`requirements-dev.txt`) |
| `make test` | the Python tests (`tests/`) and, once built, the shader translator's selftest |
| `make lint` | `ruff check` |
| `make format`, `make format-check` | `ruff format` of the new Python files (`FORMAT_PATHS` in the Makefile) |
| `make clean` | removes build output |

Downloads, all into `external/`: borealis and hacBrewPack at fixed commits,
Mbed TLS 2.16.12 (checked against its hash), the uam source, the
translator's NuGet packages, and the Python packages in
`tools/shaders/requirements.txt`, `tools/shaders/build-requirements.txt` and
`requirements-dev.txt`. No game data, keys or firmware.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Please set DEVKITPRO` | `source scripts/env.sh` |
| `Python 3.10 or newer is required` | install a newer Python (on macOS, `brew install python`) and run `source scripts/env.sh` |
| `bison 3 or newer is required` | on macOS, `brew install bison`; elsewhere, bison 3 from the system's packages |
| deko3d or uam not found | install the devkitPro packages `deko3d` and `uam` |
| `glm/vec2.hpp: No such file or directory` | install the devkitPro package `switch-glm` (a glm installed for the host does not reach the Switch compiler) |
| `make game` says keys are missing | set `O2N_KEYS` to your keyset |
| `hacbrewpack not found` | run `scripts/build-hacbrewpack.sh` |
| The install stays at "checking" | the console lacks signature patches |
| "No game files for this title" | copy the game (`sdftp.py push-game`) |
