# nx-backport

Roda jogos de Switch 2 num Switch 1 com Atmosphère, a partir do dump do seu
próprio jogo. O código do jogo roda direto na CPU do Switch 1; o projeto
supre o que falta, inclusive a API gráfica NVN do Switch 2, emulada sobre o
deko3d.

É uma cópia independente e só de linha de comando do
[Ounce2NX](https://github.com/traumzip/Ounce2NX). A origem e o que mudou estão
em [ORIGIN.md](ORIGIN.md).

## Como funciona

- **Runtime** (`src/runtime`, C com libnx e deko3d): `build/o2n-game.nso`. É
  o programa que cada título instalado abre. Ele carrega o código do jogo do
  cartão SD e supre instruções, syscalls, serviços e a NVN que o Switch 1 não
  tem.
- **App de configurações** (`src/settings`, borealis): `build/Ounce2NX.nro`,
  no menu de homebrew. Ajusta cada jogo (resolução, fps, memória, opções do
  perfil). Não abre jogos: cada jogo abre pelo menu inicial, como título
  próprio.
- **Perfis** (`games/<pasta>/`): tudo o que é específico de um jogo, como
  nome, title ID, versão do update, patches e padrões. Ver
  [docs/profile.md](docs/profile.md).
- **Pacote de shaders**: os shaders do jogo são traduzidos para a GPU do
  Switch 1 no computador (`tools/shaders`). Sem ele, o jogo roda mas não
  desenha nada.

## Jogos

- **Orbitals Deluxe Edition** (`games/orbitals`): atualização 1.0.5 (`327680`),
  experimental. Abre, passa os vídeos de abertura com som e mostra o menu
  principal, com o fundo 3D ainda incompleto, e as seleções de modo e de
  personagens. Depois da escolha, a partida começa a carregar, e o jogo
  fecha por falta de memória: o processo tem 3285 MiB no Switch 1, e o jogo
  passa de 2900 MiB mapeados antes de a partida terminar de carregar. O
  perfil pede 48 GiB de espaço de endereços em vez dos 62 GiB do jogo, que
  não cabem no Switch 1. Também faz o jogo liberar os pools de memória da
  GPU sem acesso da CPU pelo endereço de CPU da memória deles (o jogo usava
  o endereço de GPU do pool, que no runtime do Switch 1 não é o mesmo da
  CPU). O `cvars.ini` impede que carreguem 358 pacotes que a partida puxa
  sem precisar: a lista de cinemáticas do menu de debug, três níveis da
  arena do Togen que importam as mesmas cinemáticas e os níveis das outras
  regiões (Factory, Deep Matter Caves, Secret Gardens, Frozen Depths, Togen e
  outras), uns 460 MiB da carga da partida. Essas regiões ficam vazias; a
  área seguinte, o voo de saída do Settlement, continua. As 146 texturas de
  interface grandes ficam com metade da largura e da altura (`shrink =`):
  ocupam um quarto da memória, o que deve poupar uns 250 MiB do que a
  partida mantinha vivo. Ele também reduz as texturas da simulação de
  partículas na GPU para 512×512 e desliga os distance fields das malhas
  (sombras distantes, campo global usado por partículas e materiais): o
  atlas deles crescia de 64 para 128 MiB no meio da carga e derrubava a
  partida. Para a partida rodar mais leve, usa uma só cascata de sombra,
  tira o SSAO e encurta a distância de desenho, das luzes e dos níveis de
  detalhe, e faz o pós-processamento e a interface em 1280×720 em vez de
  1920×1080, com a cena no mesmo tamanho de antes. A opção "Occlusion queries" (ligada) evita que a partida congele
  logo depois da abertura, quando uma consulta de oclusão espera por um
  trabalho que ainda não foi enviado. A opção "Movies" (ligada) deixa os
  vídeos das cutscenes pularem quadros quando o jogo roda abaixo de 24 fps,
  para a imagem não ficar para trás do som.

## Requisitos

- **Sistema:** macOS em Apple silicon (arm64) ou Linux x86-64. O Linux não é
  testado neste projeto.
- **devkitPro:** em `/opt/devkitpro`, com os pacotes `switch-dev`, `deko3d`,
  `uam` e `switch-glm`.
- **Compilador:** um compilador C/C++ (no macOS, as Command Line Tools do
  Xcode).
- **Ferramentas:** git, make, cmake, ninja, curl, Python 3.10 ou mais novo,
  bison 3 ou mais novo, flex e o .NET 10 SDK. O meson e o mako vão num venv
  em `external/`, sem instalação à parte.
- **Console:** Switch 1 com Atmosphère e signature patches, e as `prod.keys`
  do próprio console.

## Instalação

1. Instale o devkitPro ([devkitpro.org](https://devkitpro.org/wiki/Getting_Started))
   e os pacotes:

   ```bash
   sudo dkp-pacman -S --needed switch-dev deko3d uam switch-glm
   ```

2. No macOS, instale o bison 3 e um Python 3.10 ou mais novo (os do sistema
   são antigos demais):

   ```bash
   brew install bison python
   ```

3. Prepare o ambiente e compile:

   ```bash
   ./scripts/bootstrap.sh
   source scripts/env.sh
   make shader-tools
   make dev-tools
   ```

O `bootstrap.sh` confere o devkitPro, cria o `.env`, compila o hacBrewPack e o
uam do projeto, baixa o borealis e compila o runtime e o app de
configurações. Rode `source scripts/env.sh` em cada terminal novo: ele
escolhe um Python 3.10 ou mais novo quando o `python3` do sistema é mais
antigo.

## Configuração

O `.env` (criado a partir do `.env.example`, fora do git):

| Variável | Para quê |
|---|---|
| `O2N_KEYS` | as `prod.keys` do seu console (padrão `~/.switch/prod.keys`) |
| `O2N_VIA` | como o `sdftp.py` chega ao cartão SD: `ftp` (padrão), `usb` (só Linux) ou a pasta do cartão montado |
| `O2N_FTP_HOST`, `O2N_FTP_PORT`, `O2N_FTP_USER`, `O2N_FTP_PASS` | o servidor FTP do console |
| `O2N_OUTPUT` | uma pasta para os títulos, fora do repositório |

## Comandos

| Comando | O que faz |
|---|---|
| `make` | runtime (`build/o2n-game.nso`) e app de configurações (`build/Ounce2NX.nro`) |
| `make shader-tools` | `ooz`, uam do projeto, tradutor de shaders e o Python do extrator, em `external/` |
| `make ooz` | o descompressor Oodle (`ooz`), em `external/bin/ooz`; o `make shader-tools` e o `make test` já o compilam |
| `make game PROFILE=games/<pasta>` | o título de um jogo, `build/games/<Nome>.nsp` (precisa das `prod.keys`) |
| `make dev-tools` | o ruff, em `external/dev-venv` |
| `make test` | os testes Python e, se o tradutor estiver compilado, o autoteste dele |
| `make lint` | `ruff check` |
| `make format` / `make format-check` | `ruff format` nos arquivos Python novos |
| `make check-public` | procura chaves, arquivos de jogo e caminhos locais na árvore |
| `make check-cave` | confere o código de cave dos perfis contra os patches |
| `make clean` | apaga o que foi compilado |

### Fluxo de um jogo

```bash
python3 -I tools/host/o2n_nup.py extract <jogo>.nup <dump>
python3 -I scripts/pack-game.py new <dump>/updates/<versão>/exefs "<Nome>" <pasta>
make game PROFILE=games/<pasta>
python3 -I scripts/sdftp.py push-settings
python3 -I scripts/sdftp.py push-game games/<pasta>
python3 -I scripts/sdftp.py push-romfs games/<pasta>
```

Depois, o pacote de shaders e, se houver, o de vídeos. O passo a passo
completo está em [docs/usage.md](docs/usage.md), e o build em
[docs/building.md](docs/building.md).

### Cvars do perfil de dispositivo

Um jogo em Unreal Engine 5 com `cvars.ini` no perfil (hoje, o Orbitals)
recebe cvars por um pacote de sobreposição da RomFS, sem mexer no dump:

```bash
python3 -I tools/host/o2n_cvarpack.py <dump>/updates/<versão>/romfs games/<pasta>/cvars.ini <saída>/movies.pack
```

O `cvars.ini` diz o `.pak`, o ini e os arquivos que o jogo nunca lê e cujo
espaço o ini novo ocupa (`pak`, `ini`, `room`). Depois vem uma seção por
perfil de dispositivo, com linhas `cvar = valor`. Antes da primeira seção,
`utoc` e `block` impedem que pacotes carreguem: `utoc` é a tabela do
contêiner IoStore e `block`, os caminhos dos pacotes no índice dela,
separados por espaço; a linha `block =` pode se repetir, e cada uma soma os
seus. Cada pacote sai do registro de pacotes do contêiner (o container
header, um bloco sem compressão no `.ucas`, onde o ID dele passa a ser o
vizinho livre), e o tipo do dado dele vira 0 na tabela: o carregador do jogo
não o acha nem puxa o que ele importa. As mudanças de todos os pacotes cabem
em duas faixas do pacote de sobreposição, uma na tabela e uma no `.ucas`; a
ferramenta para com erro se o registro estiver comprimido, faltar ou não
tiver o pacote.

A linha `shrink =` (também com `utoc`, também repetível) leva texturas à
metade da largura e da altura. Vale para texturas de um só nível, sem
compressão de GPU, em BGRA8 ou RGBA8, como as de interface. A ferramenta
reescreve o pacote com o nível menor e o guarda com Zlib no espaço dos
blocos antigos dele no `.ucas`. O tamanho que a interface lê continua o
cheio. Ela para com erro se a textura não servir, se não couber, se o
caminho vier duas vezes ou também estiver em `block =`. Imprime uma linha
por textura, com os tamanhos e o espaço usado.

Aponte o `movie_pack` do
`local.ini` para o pacote e envie com
`python3 -I scripts/sdftp.py push-movies games/<pasta>`. Cada jogo tem um
só `movies.pack`: o de cvars toma o lugar do de vídeos.

## Cartão SD: não misture com o Ounce2NX oficial

O app, a pasta `/switch/ounce2nx/` e o runtime têm os mesmos nomes do
Ounce2NX. Num cartão com os dois, um sobrescreve o outro.

## Aviso legal

Use só dumps de jogos que você tem, num console que é seu.

O projeto não contém arquivos de jogo, chaves nem código da Nintendo. As
chaves ficam no seu computador e só servem para empacotar o título. O que
você gera a partir do dump (títulos, pacotes de shaders e de vídeos) contém
dados do jogo: não compartilhe.

O projeto não tem relação com a Nintendo. Nintendo Switch é marca da
Nintendo. Os nomes dos jogos pertencem aos donos.

## Créditos

Os do Ounce2NX, de onde vem o código:

- [devkitPro](https://devkitpro.org/), [libnx](https://github.com/switchbrew/libnx),
  deko3d e uam: toolchain, biblioteca do sistema e gráficos
- [nxnative](https://github.com/seedds/nxnative): o protocolo do decodificador
  de vídeo, o decodificador de shaders do Switch 2, o desenho do extrator de
  shaders e o leitor de arquivos CRA
- A biblioteca de shaders do Ryujinx: tradução de shaders
- [Atmosphère](https://github.com/Atmosphere-NX/Atmosphere): referência do
  kernel
- [nx-hbloader](https://github.com/switchbrew/nx-hbloader): como o código do
  jogo é carregado
- [libvpx](https://chromium.googlesource.com/webm/libvpx): decodificação de
  vídeo
- [AMD FidelityFX Super Resolution 1](https://github.com/GPUOpen-Effects/FidelityFX-FSR):
  upscaling
- FXAA 3.11, de Timothy Lottes: o algoritmo de anti-aliasing
- [borealis](https://github.com/xfangfang/borealis): a interface do app de
  configurações
- [hacBrewPack](https://github.com/gayhearts/hacBrewPack) e
  [Mbed TLS](https://github.com/Mbed-TLS/mbedtls): empacotamento do NSP
- O runtime do .NET, no tradutor de shaders

Deste projeto:

- [ooz](https://github.com/ryandrake08/ooz), do ooz de Powzix: descompressão
  Oodle dos shaders de jogos em Unreal Engine 5

Textos de licença: [docs/licences.md](docs/licences.md).

## Licença

MIT, ver [LICENSE](LICENSE). A origem do código está em [ORIGIN.md](ORIGIN.md).

O `ooz`, em `third_party/ooz`, é GPL-3.0. Ele é compilado como programa à parte
(`external/bin/ooz`), que o extrator de shaders roda como outro processo.
