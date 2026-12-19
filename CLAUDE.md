# nx-backport

Jogos de Switch 2 no Switch 1, só por linha de comando. Cópia do Ounce2NX
(origem em `ORIGIN.md`). Um perfil por jogo em `games/<pasta>/`.

## Stack

- Runtime e app de configurações: C/C++ com devkitA64, libnx, deko3d e
  borealis (`src/`, `app/Makefile`, `scripts/build-settings.sh`).
- Ferramentas do PC: Python 3.10 ou mais novo (`scripts/`, `tools/host`,
  `tools/shaders`), .NET 10 (`tools/shaders/xlate`), uam com meson.
- Descompressor Oodle: ooz (C++, GPL-3.0) em `third_party/ooz`, programa à
  parte (`external/bin/ooz`).
- Testes: `unittest` em `tests/`. Lint e formatação: ruff (`pyproject.toml`).

## Comandos

```bash
./scripts/bootstrap.sh              # primeira vez: confere, cria .env e compila
source scripts/env.sh               # em cada terminal novo
make                                # runtime e app de configurações
make shader-tools                   # ooz, uam, tradutor e Python do extrator
make ooz                            # descompressor Oodle em external/bin/ooz
make game PROFILE=games/<pasta>     # o título de um jogo
make dev-tools                      # ruff em external/dev-venv
make test                           # testes Python e autoteste do tradutor
make lint                           # ruff check
make format                         # ruff format (só FORMAT_PATHS)
make check-public                   # nada privado na árvore
```

## Regras do projeto

- O código herdado do Ounce2NX não é reformatado e os comentários dele não
  são mexidos. O `make format` só cobre os arquivos novos, listados em
  `FORMAT_PATHS` no `Makefile`.
- Nomes internos herdados (`o2n_*`, `Ounce2NX.nro`, `/switch/ounce2nx/`)
  ficam como estão.
- Dumps, chaves, pacotes de shaders, títulos e logs nunca entram no
  repositório. Os testes usam dados montados no próprio teste.
- Antes de terminar: `make test`, `make lint`, `make format-check` e
  `make check-public`.
