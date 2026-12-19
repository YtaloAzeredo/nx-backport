# ooz (descompressor Oodle)

Descompressor aberto dos formatos Oodle: Kraken, Mermaid, Selkie, Leviathan, LZNA e
Bitknit. O projeto usa o `ooz` para descomprimir os grupos de shaders dos jogos em
Unreal Engine 5, que vêm em contêineres IoStore com compressão Oodle.

## Origem

- **Repositório:** https://github.com/ryandrake08/ooz, um fork de
  https://github.com/powzix/ooz que compila no Linux e no macOS.
- **Commit:** `9d588d4884be2047ea5c80a324a75f1aa11e6e10`.
- **Licença:** GPL-3.0 ou posterior. O texto está em [COPYING](COPYING), e o aviso de
  copyright ("Copyright (C) 2016, Powzix") está no topo de `kraken.cpp`. No original,
  `bitknit.cpp` e `lzna.cpp` não têm cabeçalho.

O `ooz` é compilado como programa à parte, `external/bin/ooz`. O extrator de shaders o
roda como outro processo (`tools/shaders/o2n_oodle.py`), e nenhum outro código do projeto
linka com ele. Por isso o resto do projeto continua MIT.

## O que foi copiado

- `kraken.cpp`, `bitknit.cpp`, `lzna.cpp` e `stdafx.h`;
- `testdata/xml.mermaid` e `testdata/xml.selkie`: o `xml` do corpus Silesia comprimido em
  Mermaid e em Selkie, usado pelos testes (`tests/test_ooz.py`).

Ficaram de fora:

- `Makefile` e `.gitignore`: o `Makefile` da raiz compila o `ooz`;
- `README.md`: trocado por este;
- `ooz.sln`, `ooz.vcxproj`, `ooz.vcxproj.filters`, `stdafx.cpp` e `targetver.h`: só do
  build no Windows;
- 70 dos 72 arquivos de `testdata`, que juntos têm 313 MB.

## Mudanças deste projeto

Em 2026-12-19, para compilar em arm64 (Apple silicon):

- `stdafx.h`: no ramo que não é Windows, `#include <emmintrin.h>` virou
  `#include "sse_portable.h"`. É a única linha mudada no código copiado.
- `sse_portable.h`, arquivo novo: os intrínsecos SSE que o `ooz` usa, com os mesmos
  nomes e tipos, reescritos em C++ portátil (cópias de 16 bytes e laços simples). Nenhuma
  biblioteca externa foi usada.

## Como compila

```bash
make ooz
```

Gera `external/bin/ooz` com o compilador C++ do sistema (`c++`, ou outro em
`HOST_CXX`). O `make shader-tools` e o `make test` já compilam o `ooz`.

## Como foi verificado

- Os 72 arquivos de `testdata` do fork (12 arquivos do corpus nos 6 formatos),
  descomprimidos pelo `external/bin/ooz` em arm64, são iguais byte a byte aos do
  `silesia.zip` de https://sun.aei.polsl.pl//~sdeor/corpus/silesia.zip.
- No `make test`, `xml.mermaid` e `xml.selkie` descomprimem para 5.345.280 bytes, com
  SHA-256 `0e82e54e695c1938e4193448022543845b33020c8be6bf3bf3ead2224903e08c`.

## Limites

- Não é seguro contra entradas malformadas. Ele só lê dados do dump do próprio usuário.
- Não percebe quando o tamanho declarado está errado: devolve o número de bytes pedido,
  sem erro. Quem chama precisa conferir a saída por hash ou pelo formato.
- `--dll` e `-z` (comprimir) usam a DLL `oo2core` da Epic, que não existe fora do
  Windows.
