SHELL := /bin/bash

DEVKITPRO ?= /opt/devkitpro
DEVKITARM := $(DEVKITPRO)/devkitARM
DEVKITA64 := $(DEVKITPRO)/devkitA64
export DEVKITPRO
export DEVKITARM
export DEVKITA64
export PATH := $(CURDIR)/external/pybin:$(DEVKITPRO)/tools/bin:$(DEVKITPRO)/devkitA64/bin:$(PATH)
PYTHON := $(or $(shell PATH="$(PATH)" command -v python3),python3)

.PHONY: all app game ooz shader-tools check-cave check-public dev-tools test lint format format-check clean

all: app

# build/o2n-game.nso + .npdm (the runtime every game title runs) and
# build/Ounce2NX.nro (the settings app: src/settings, borealis, CMake).
app:
	$(MAKE) -C app FRONT=game
	./scripts/build-settings.sh switch

# One game's installable title, build/games/<name>.nsp, from a game profile
# (see scripts/pack-game.py).
game: app
	@if [ -z "$(PROFILE)" ]; then echo "game: set PROFILE=games/<folder> (a game profile, docs/profile.md)"; exit 2; fi
	python3 -I scripts/pack-game.py pack "$(PROFILE)"

HOST_CXX ?= c++
OOZ_SRC := $(wildcard third_party/ooz/*.cpp)
OOZ_HDR := $(wildcard third_party/ooz/*.h)

ooz: external/bin/ooz

external/bin/ooz: $(OOZ_SRC) $(OOZ_HDR)
	mkdir -p external/bin
	$(HOST_CXX) -O2 -o $@ $(OOZ_SRC)

# The offline shader tools under external/ (uam with Ounce2NX's patch, the
# translator, Python for the extractor): needs meson, ninja, mako and the
# .NET 10 SDK. See docs/building.md.
shader-tools: ooz
	./scripts/build-shader-tools.sh

# The profiles' cave code (games/*/asm) against the .ini files
# scripts/o2n_cave.py made from it. Needs devkitA64.
CAVE_SRC := $(wildcard games/*/asm/*.s games/*/versions/*/asm/*.s)
check-cave:
	@if [ -z "$(strip $(CAVE_SRC))" ]; then echo "check-cave: no cave sources"; \
	else python3 -I scripts/o2n_cave.py --check $(CAVE_SRC) && echo "check-cave: $(words $(CAVE_SRC)) source(s) match"; fi

# No private data, local paths or game files in the tree.
check-public:
	./scripts/check-public-tree.sh

FORMAT_PATHS := tests tools/shaders/o2n_oodle.py tools/shaders/o2n_iostore.py tools/host/o2n_cvarpack.py tools/host/o2n_texshrink.py tools/host/o2n_drawdump.py

dev-tools:
	"$(PYTHON)" -m venv external/dev-venv
	external/dev-venv/bin/python3 -m pip install -r requirements-dev.txt

test: ooz
	"$(PYTHON)" -I -m unittest discover -s tests -t . -v
	@if [ -f external/xlate/o2n_xlate.dll ]; then dotnet external/xlate/o2n_xlate.dll selftest; \
	else echo "test: translator selftest skipped (make shader-tools)"; fi

lint:
	external/dev-venv/bin/ruff check .

format:
	external/dev-venv/bin/ruff format $(FORMAT_PATHS)

format-check:
	external/dev-venv/bin/ruff format --check $(FORMAT_PATHS)

clean:
	$(MAKE) -C app FRONT=game clean
	rm -rf app/build/settings-ui build/settings-desktop
	rm -rf build
