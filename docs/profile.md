# Game profiles

A game profile holds everything specific to one game: its name, title ID,
the update it is made for, and its patches and settings rows. Each is a
folder in `games/`:

```
games/<folder>/
├─ profile.ini        name, title ID, version, memory, settings defaults
├─ patches/*.ini      patches and option sets, read in name order
├─ asm/*.s            cave code, turned into patches/*.ini (optional)
├─ custom_shaders/    replacement shaders (optional)
└─ local.ini          your paths (git-ignored)
```

The files read as one: `profile.ini`, then `patches/*.ini` in name order,
then `local.ini`. A key in the wrong file stops the tools with the file and
line.

## A new profile

No tool makes the patches: a game needs patches made for it. The profile
itself starts with:

```bash
python3 -I scripts/pack-game.py new <dump>/updates/<version>/exefs "<Name>" <folder>
```

This writes `profile.ini` with a new title ID and `local.ini` with the dump
path. A new profile has no patches: whether the game runs is up to the
runtime.

## local.ini

Your own paths, never committed. Copy `games/local.ini.template` to
`games/<folder>/local.ini` and fill in what you need:

| Key | Meaning |
|---|---|
| `exefs` | the dump's `exefs` folder; the `romfs` folder beside it is used too |
| `icon` | the home-screen icon: a 256x256 baseline JPEG, at most 128 KiB |
| `shader_pack` | the game's shader pack |
| `movie_pack` | the game's movie pack |
| `dlc` | a folder with the game's DLC, when they are not in `dlc/` of the dump folder |
| `dlc_off` | the IDs of the DLC not to copy, separated by spaces |
| `handheld_clocks`, `movie_size`, `movie_fps` | from older versions, no longer read |

The dump must be the update the profile is made for. Its modules are
compared with the profile's `module_id` lines, and another update is
refused.

## Title keys

These go into the title (NSP). After a change, build and install it again.

| Key | Meaning |
|---|---|
| `name` | the home-screen name |
| `folder` | the game's folder on the SD card (letters, digits, `._-`) |
| `title_id` | the title's ID, `0100xxxxxxxxx000`. Keep it: save data follows it |
| `version` | the update the patches are made for (`0` for the base game) |
| `module_id` | `<module> <build ID>`: the code the patches are made for |
| `author`, `display_version` | shown in the title's details |
| `game_version` | the game's own name of that update (`1.1.1`) |
| `experimental = 1` | a profile still being made |
| `overclocking = required` | the game needs the console overclocked to play well (default `not_required`) |
| `save_size`, `save_journal_size` | save data sizes in bytes |
| `system_resource_mib` | the kernel memory for the game's page tables, in MiB, even, 2 to 128 (default 48, from `config/game.npdm.json`); it comes out of the memory the game can map |

## Game keys

Everything else goes to the console in `game.ini` (`sdftp.py push-ini`, no
new title needed). A key `sdftp.py` does not know stops the write, so none
is left out:

- memory: `memory = lazy | real`, `lazy_heap_mib`, `lazy_chunk_kib`,
  `read_low_memory_mib` (0 to 1024, default 0: under this many MiB free, a
  read of 128 KiB or more of the game's files waits up to half a second for
  the game to free memory), `texture_half_unmipped = on | off` (default
  `off`: 2D color textures of one level, 8 bits a channel and 2048 pixels or
  more on their longer side, that the game fills in a shader-code pool
  before it makes them, are kept at half size; the game still sees the full
  size, and a boot self-test turns it off for the run if it fails);
- settings defaults: `render`, `dynamic_floor`, `texture_size`,
  `performance_profile` and the like, as in `config/settings.ini.example`;
- patches, options, scene sizes, shader swaps and GPU switches.

The profiles in `games/` show them in use, each with a comment. Some of
the GPU and timing keys:

| Key | What it does |
|---|---|
| `gpu_render_condition = on \| off` | the game's occlusion tests reach the GPU, so hidden objects are not drawn (default `on`) |
| `gpu_gs_fold = on \| off` | geometry shaders that only copy a triangle into several layers, such as a shadow map's, run as plain draws, which is much faster (default `on`). It uses the list `shaders.gsfold` the shader build writes next to the pack |
| `gpu_ubo_gather = on \| off \| alternate` | the words a shader stage reads from uniform buffer 0 for its texture handles and storage buffers are copied from the game's memory once for the stage, not one at a time for each binding (default `on`). `alternate` switches it at every frame pacing summary, to compare the replay times the summary lists |
| `gpu_sync_park = on \| off \| alternate` | a sync wait the game hands to the graphics service thread (a sync a command buffer fences) waits there without holding the thread once its turn comes: the work queued after it is replayed and sent to the GPU meanwhile, and the wait is answered when the GPU passes the fence it had then, or when its time is up (default `on`). `off` holds the thread in the fence wait, as before. `alternate` switches it at every frame pacing summary, to compare the GPU gaps the summary lists |
| `gpu_bind_cache = on \| off \| alternate` | a draw sends only the graphics bindings that changed since its queue last sent them (default `on`; with `on`, one frame in 8 sends all of them, to compare in the frame pacing summary). `alternate` switches it at every summary |
| `gpu_target_barrier = on \| every \| off \| alternate` | the barrier the Switch 1 driver adds where the game drew and then binds other render targets with no barrier between (default `on`). `on` sends it just before the next work that may read those targets, and leaves it out when the same targets come back first or the game's own barrier covers the draws; `every` sends it at each such bind, as before; `alternate` switches it on and off at every frame pacing summary |
| `present_pacing = on \| off` | the game starts its next frame later when it would only wait for the screen, so input shows up sooner (default `off`) |
| `gpu_swapchain_images = game \| 2 \| 3 \| 4` | how many screen images the game gets (default `game`, its own count). Fewer means less input lag, and a late frame shows the last picture once more |
| `nvn_command_min = 512 \| 1024 \| 2048 \| 4096 \| 8192` | the smallest piece of command memory the game asks for at a time (default `512`) |
| `frame_steps = <module>+0x<offset> 0x<word> x<n> [max<k>]` | at a frame limit below the game's own rate, the game runs several steps of play in each frame instead of drawing frames nobody sees. It needs a hook in the game's code and changes the order of the game's logic, so it can stop a game mode; no profile uses it now (Mario Tennis Fever's frames not shown run the game's logic only instead) |

## Patches

A patch replaces one 32-bit word in the game's code or read-only data. The
old word is checked first; a mismatch stops the boot with the reason.

```
patch = <module>+0x<offset> 0x<old word> 0x<new word> [note]
```

`<module>` is `main`, `rtld`, `sdk`, `subsdk0` to `subsdk9`, or `nro<n>` for
a module the game loads later. Code that does not fit in place goes into the
code cave, module `cave`:

```
patch = main+0x<offset> 0x<old word> b:cave+0x<offset> [note]
patch = cave+0x<offset> 0x0 0x<new word> [note]
```

Longer cave code is written as `asm/<name>.s` and turned into
`patches/<name>.ini` with `scripts/o2n_cave.py`. `make check-cave` checks
that the two match.

```bash
python3 -I scripts/o2n_cave.py games/<folder>/asm/<name>.s
```

## Options

An option is a row in the settings app that turns patches on or off:

```
option = <name> <on|off> <Label>
patch = @<name> main+0x<offset> 0x<old word> 0x<new word> [note]
```

A name `<group>:<value>` makes the option one choice of a row, and a label
`<Row>: <Choice>` names both. At most one choice of a group is on:

```
option = shadow:full off Shadow map: 2048 (the game's)
option = shadow:half off Shadow map: 1024
option = shadow:off on Shadow map: Off
```

A choice can also turn on the runtime's FXAA. A game that anti-aliases
with DLSS gets none on the Switch 1, because the runtime's DLSS stand-in
reads no motion vectors. With this line the stand-in runs FXAA on the scene
before it upscales it, while that choice is on:

```
option = aa:fxaa on Anti-aliasing: Forced FXAA
option = aa:off off Anti-aliasing: Off
scene_fxaa = @aa:fxaa on
```

If the game also has an anti-aliasing pass of its own, patch it off in the
same choice, so the two don't both run.

## Thread priorities after a graphics wait

Over a long session, a game's background threads could end up with a higher
priority than the game gave them, as high as the threads that draw each
frame. They then took CPU time from that work, and frames got slower. So
after a thread waits for the runtime's graphics helper, the runtime now
gives it back the priority the game gave it. While a background thread uses
the helper, it runs just above the game's main thread, so the main thread
never waits behind it.

If a game runs worse with this, this line in its profile brings back the
old behaviour:

```
caller_priority = current
```

## Game threads on the console's core 3

A Switch 1 application has cores 0 to 2, and Horizon's system services run
on core 3. With `fourth_core = service` or `on`, the runtime's graphics
thread runs there too. A profile can also let some of the game's threads
use core 3, by how their names start:

```
core3_threads = AK, Foreground Worker
```

The names are separated by commas, at most 8 in all (several lines add
up), each 1 to 31 characters. A thread whose name starts with one of them
keeps its own priority and the cores it asked for, and gets core 3 as well,
so it runs there whenever core 3 has nothing else to run. A thread the game
keeps on a single core is left alone. With `fourth_core = off` the key does
nothing. When core 3 was idle less than 5% of the time over 100 ms, the
runtime takes it back from these threads for 20 ms, so the system's own
threads on it get their turn. The game was told it has cores 0 to 2, so a
game thread on core 3 that it did not pin to its own core 3 is told it runs
on core 0.

The log names each game thread when it starts, and every 5 seconds lists
the threads the key moved, their CPU time and how idle core 3 was.

## Several updates

A profile can cover more than one update of a game. Each update gets a
folder `versions/<version>/` with its own `version.ini` (its `module_id`
lines) and `patches/`; `profile.ini` then has no `version` and no
`module_id`. The update in use is the one of the chosen dump.

## What a profile may hold

Names, title IDs, offsets, patch words, shader keys, option labels and short
comments. Never the game's code or data, its icon or other art, or logs.
`make check-public` refuses images under `games/`, a committed `local.ini`
and local paths.
