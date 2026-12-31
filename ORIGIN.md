# Origem

Este projeto começou como cópia do Ounce2NX:

- **Repositório:** https://github.com/traumzip/Ounce2NX
- **Commit:** `d42c9c46c54e927bdc6679576cc318cc84638acb`, a árvore copiada
  por `git archive`, sem o histórico.
- **Licença:** MIT, "Copyright (c) 2026 Ounce2NX contributors", mantida em
  [LICENSE](LICENSE). Os avisos de copyright dos arquivos e de
  `third_party/` foram mantidos.

Daqui em diante o código é deste projeto. Correções do original são trazidas
à mão.

## Outras origens

- **ooz:** `third_party/ooz`, de https://github.com/ryandrake08/ooz no commit
  `9d588d4884be2047ea5c80a324a75f1aa11e6e10`, sob GPL-3.0. Origem, licença e
  mudanças estão em [third_party/ooz/README.md](third_party/ooz/README.md).

## O que ficou de fora

- **App desktop:** `src/gui/`, `tools/engine/` (`o2n_engine.py`,
  `o2n_fetch.py`) e `docs/gui.md`.
- **Scripts do app desktop e das releases:** `scripts/build-gui.sh`,
  `fetch-pfd.sh`, `fetch-fonts.sh`, `build-appimage.sh`, `test-appimage.sh`,
  `build-toolkit.py` e `release-notes.sh`.
- **CI:** `.github/`.
- **Perfis de jogo:** `games/bananza`, `fast-fusion`, `mariotennis`,
  `mewgenics` e `pokopia`, com os `custom_shaders` deles.
- **Só do app desktop ou do AppImage:** `third_party/stb/` (o conversor de
  ícones do app) e os textos de licença `SDL2-libm.txt`, `SDL2-qsort.txt`,
  `libfuse-LGPL-2.1.txt`, `lz4-library.txt`, `musl.txt`, `squashfuse.txt`,
  `type2-runtime.txt`, `zlib.txt`, `zstd.txt` e `python/`.
- O `README.md` original, trocado por um novo em pt-BR.

O `CHANGELOG.md` é o histórico do Ounce2NX até a 0.1.6, mantido como está.

## O que mudou

- **`Makefile`:**
  - sem o alvo `gui`;
  - `external/pybin` no `PATH` e a variável `PYTHON`, porque o GNU Make 3.81
    do macOS ignora o `PATH` exportado em comandos simples;
  - `check-cave` aceita a lista vazia;
  - alvos novos `dev-tools`, `test`, `lint`, `format` e `format-check`.
- **`app/Makefile`:** grava e lê o arquivo `uam-kind` com `$(shell ...)` em
  vez de `$(file ...)`, que o GNU Make 3.81 do macOS não tem (o build do
  runtime parava com `No rule to make target 'uam-kind'`).
- **`scripts/env.sh`:** escolhe o `python3.N` mais novo (N de 20 a 10)
  quando o `python3` é mais antigo que o 3.10 e o liga em
  `external/pybin/python3`.
- **`scripts/bootstrap.sh`:**
  - recusa Python mais antigo que o 3.10;
  - compila o hacBrewPack em qualquer sistema, não só no Linux;
  - não lista mais o meson entre as ferramentas que faltam.
- **`scripts/check-public-tree.sh`:** no macOS passava sem verificar. Agora
  usa `stat -f` como reserva, monta o padrão de title ID com `awk` e separa
  os nomes com `grep --null`. No modo git, lê os nomes com `git ls-files -z`:
  antes, nomes com acento vinham entre aspas e escapavam das checagens.
- **`scripts/build-hacbrewpack.sh`:** `sha256sum` ou `shasum`, `sed` sem
  `-i`, núcleos por `getconf` e a checagem com `nm` aceita o `_` dos
  símbolos do macOS.
- **`scripts/build-shader-tools.sh`:**
  - hash portátil;
  - meson, mako e setuptools num venv próprio, `external/build-venv`
    (`tools/shaders/build-requirements.txt`), porque o uam ainda usa
    `distutils`;
  - exige bison 3 ou mais novo e usa o do Homebrew quando o do sistema é
    antigo;
  - o RID do macOS no modo `O2N_XLATE_SELF_CONTAINED=1`. Esse modo ainda não
    funciona no macOS com o .NET do Homebrew: o script não acha os textos de
    licença do .NET.
- **`tools/shaders/o2n_shbuild.py`:** mede a memória livre no macOS com
  `vm_stat`; antes ficava sem limite. Com menos de 2 GiB livres, o limite dos
  compiles virava negativo, ou seja, nenhum limite; agora roda um compile por
  vez (`compile_budget`).
- **`tools/shaders/o2n_shbuild.py`, entrada dos geometry shaders:** no
  original, um geometry shader que não é pass-through era traduzido como se
  recebesse pontos. O código do Switch 2 lê do hardware quantos vértices a
  primitiva tem, e a tradução trocava esse número por 1. Assim, todo vértice
  depois do primeiro ficava fora do alcance, e os triângulos saíam
  degenerados. Agora todo job de geometry shader leva `gs_input`
  `triangles`, a primitiva que os jogos UE5 mandam a esses shaders (uma
  primitiva de ponto ou linha só lê vértices que existem). Um shader já
  traduzido com outra entrada é traduzido de novo (`gs_fields` e
  `gs_stale`, teste em `tests/test_shbuild_gs.py`).
- **`tools/shaders/o2n_shextract.py`:** lê os shaders dos contêineres IoStore
  da Unreal Engine 5 (`.utoc` com `.ucas`) pelo `tools/shaders/o2n_iostore.py`,
  novo, e para antes de começar quando falta o `external/bin/ooz`. O `.ucas`
  desses contêineres deixa de ser lido como dado bruto.
- **`scripts/collect-licenses.py` e `third_party/licenses/`:** só as partes
  `settings`, `runtime` e `tools`. A parte `tools` só funciona depois de um
  build self-contained do tradutor, que traz as licenças do .NET.
- **Runtime, área de stubs:** o original punha uma área só, depois de todos
  os módulos, e um desvio alcança ±128 MiB. No Orbitals Deluxe Edition, o
  `rtld` e o começo do `main` ficavam fora de alcance e o boot parava no
  rewrite. Agora cada módulo tem a sua área logo abaixo dele
  (`src/runtime/layout.c`), com um alvo do rewrite por módulo e uma faixa
  escondida por área no gate (`src/runtime/boot.c`, `include/o2n/gate.h`).
  O cave do perfil fica na área do `main`. Um autoteste novo no boot
  (`src/runtime/layout_selftest.c`) confere o layout e a mudança de lugar
  dos módulos.
- **Runtime, limites de textura:** o original respondia 0 aos itens `0x2d`,
  `0x3d` e `0x40` do `nvnDeviceGetInteger` (camadas, tamanho de textura e de
  cube map), e a validação de textura do UE5 reprovava toda textura. Agora o
  runtime responde os limites da GPU do Switch 1, 2048, 16384 e 16384
  (`src/common/nvn_fmt.c`, itens em `include/o2n/nvn_fmt.h`), conferidos
  por um autoteste no boot (`src/runtime/nvn_info_selftest.c`).
- **Runtime, GameChat:** o original não tinha hook para o `nn::chat`, e o
  SDK esperava para sempre no `sm` pelo serviço `chat:u`, que o Switch 1 não
  tem. Agora `nn::chat::Initialize` não faz nada e `nn::chat::IsChatting`
  responde que não (`src/runtime/s2only.c`, tabela em `src/runtime/gfx.c`).
- **Runtime, número do quadro:** o original não tinha hook para
  `nn::vi::GetLatestFrameNumber`, que o SDK repassa à biblioteca de vídeo do
  Switch 2 (`nn::vi2`), e o jogo saltava para o endereço 0. Agora o hook
  responde com os quadros que o runtime já mostrou (`src/runtime/gfx.c`).
- **Runtime, Opus por hardware:** o original não tinha hook para o
  gerenciador de Opus por hardware do Switch 2 (`nn::codec::hwacod`), e o
  SDK mandava ao `hwopus` um comando que o Switch 1 não tem. Agora o
  gerenciador fica vazio e o Wwise do jogo decodifica Opus por software; as
  outras funções do gerenciador param o jogo e mostram o nome
  (`src/runtime/s2only.c`, tabela em `src/runtime/gfx.c`).
- **Runtime, histórico de quadros:** o original não tinha hook para
  `nn::vi::ListFrameHistory`, cujo histórico o SDK só preenche quando ele
  mesmo apresenta os quadros pelo `nn::vi2`. Com o runtime apresentando, o
  histórico ficava vazio e o controle de ritmo de quadros do UE5 esperava
  para sempre. Agora o runtime guarda o tick das últimas 8 apresentações e o
  hook responde com elas, da mais nova para a mais velha, com os números que
  o `GetLatestFrameNumber` já usa (`src/runtime/frame_history.c`, hook em
  `src/runtime/gfx.c`, autoteste de boot em
  `src/runtime/frame_history_selftest.c`).
- **Runtime, saída de som:** o original não tinha hook para os streams de
  saída do Switch 2 (`nn::audio::OpenOutputStream` e companhia), que o SDK
  abre pelo gerenciador de dispositivos de áudio (`auddmg:u`), ausente no
  Switch 1. O SDK esperava para sempre no `sm`; depois que o
  `devmgr::Initialize` passou a falhar, o Wwise ficava mudo. Agora o runtime
  toca cada stream pelo `AudioOut` do próprio SDK, que chega ao `audout:u`
  do Switch 1: 48 kHz, estéreo, 16 bits, em blocos de 1024 quadros na
  memória do runtime, de 4 a 8 blocos por stream. Amostras float ou de 16
  bits, com ganho; 5.1 e 7.1 são mixados para estéreo
  (`src/runtime/s2audio.c`, tabela em
  `src/runtime/gfx.c`, autoteste de boot em
  `src/runtime/s2audio_selftest.c`).
- **Runtime, rascunho da primeira fila:** no original, um pacote de shaders
  cujo cabeçalho diz que nenhum módulo gráfico precisa de rascunho era
  tratado como pacote nenhum, e a primeira fila de GPU reservava o padrão
  (0x1a000 por warp, 26 MiB no Switch 1). Agora o padrão só vale sem pacote
  aberto; com pacote, a fila fica com o que os módulos gráficos pedem, no
  mínimo o das outras filas (2 MiB), como o `o2n_shpack.py` já calculava. Um
  compute que precisa de mais vai para a fila extra, como antes
  (`o2n_nvn_queue_scratch` em `src/runtime/nvn_dk.c`, autoteste de boot em
  `src/runtime/nvn_scratch_selftest.c`).
- **Runtime, memória do jogo por chamador:** o original contava os
  `MapPhysicalMemory` do jogo só no total. Agora cada mapeamento soma seus
  bytes à cadeia de chamadas que o pediu, e o status final lista as 32 que
  mais mapearam (`src/runtime/mapsite.c`, chamado em `src/runtime/gate.c`,
  autoteste de boot em `src/runtime/mapsite_selftest.c`). Cada cadeia guarda
  até 24 quadros, e a chave usa os 8 primeiros. A tabela tem 512 cadeias;
  cheia, a cadeia nova toma o lugar da menor e herda os bytes dela. Cada
  linha diz até quanto pode ser dessas cadeias trocadas. As pilhas do log
  passam de 12 para 24 quadros. Cada pedaço de 64 KiB da região de alias
  guarda qual cadeia o mapeou, então um `UnmapPhysicalMemory` sai da cadeia
  dona, e cada linha diz quanto dela ainda está mapeado, quanto saiu e o
  maior mapeamento dela; o que não é de cadeia nenhuma aparece no total.
  As 8 maiores também saem a cada 12 status com mudança e em todo relatório
  de travamento (`o2n_gate_map_sites_report`), para uma rodada fechada à mão
  ainda mostrar quem ocupa a memória.
- **Runtime, ordem das leituras:** o original só listava os arquivos lidos
  e as últimas leituras perto de um endereço. Agora o status final também
  lista as últimas 16384 leituras do jogo em ordem, com as leituras
  seguidas do mesmo arquivo juntas (`o2n_romfs_io_log_order` em
  `src/runtime/romfs_io.c`).
- **Runtime, leituras com pouca memória:** chave nova `read_low_memory_mib`
  (0 a 1024, padrão 0, desligada). Com menos memória livre que isso, uma
  leitura de 128 KiB ou mais espera, em passos de 10 ms e até 500 ms, o
  jogo liberar o que já leu. O status diz quantas esperaram e por quanto
  tempo (`src/runtime/romfs_io.c`, chave em `src/common/config.c`). No
  Orbitals ela piorou o carregamento: o UE só libera memória depois que as
  leituras terminam, então cada leitura esperava os 500 ms inteiros. O
  perfil não usa a chave.
- **`tools/host/o2n_cvarpack.py`, novo:** muda cvars no ini de perfis de
  dispositivo de um `.pak` da Unreal Engine 5 (versão 11) e grava só os
  bytes que mudam como pacote de sobreposição da RomFS (`movies.pack`, no
  formato de `include/o2n/romfs.h`, escrito pelo `o2n_movies.py`). Os cvars
  vêm do `cvars.ini` do perfil, com uma seção por perfil de dispositivo. O
  ini novo vai sem compressão para o lugar de arquivos que o jogo nunca lê
  (`room`), e o pacote leva três faixas: o ini, a entrada dele no índice do
  pak e o hash do índice. Sem espaço, a ferramenta para e diz quantos bytes
  o ini precisa. No Orbitals (`games/orbitals/cvars.ini`), além dos cvars
  de renderização que o pacote já levava, o jogo passa a coletar lixo
  durante o carregamento e mais cedo com pouca memória
  (`gc.PerformGCWhileAsyncLoading`, `gc.LowMemory.MemoryThresholdMB`,
  `gc.LowMemory.TimeBetweenPurgingPendingKillObjects`,
  `gc.TimeBetweenPurgingPendingKillObjects`). Na carga da partida, a thread
  de IO do UE lê pacotes muito à frente do carregador (1,2 GB de buffers
  esperando no fim da rodada 11): uma alocação sem memória passa a esperar
  até 60 s em vez de 200 ms antes de abortar
  (`nn.memory.MaxCommitIterations`, `nn.memory.CommitIterationSleepTime`),
  as leituras terminam na ordem em que o carregador pediu
  (`s.IoDispatcherSortRequestsByOffset = 0`), e o pool de streaming de
  texturas cai para 128 MiB. A partida também puxa uns cem níveis de outras
  regiões ao mesmo tempo (o sistema de level sets do jogo e as LevelSequences
  que o núcleo importa; não há cvar nem ini que escolha menos): depois do
  primeiro segundo, um pedido de nível por vez
  (`s.MaxLevelRequestsAtOnceWhileInMatch = 1`). Na rodada 16, a partida
  morreu ao criar uma textura de 128 MiB: o atlas de bricks dos distance
  fields das malhas (`FDistanceFieldSceneData::ResizeBrickAtlasIfNeeded`,
  1024×1024×128 em R8), que já ocupava 64 MiB e crescia com os mips de
  distance field lidos com as malhas. O `cvars.ini` tira o suporte do
  projeto a distance fields (`r.GenerateMeshDistanceFields = 0`, que o
  `DoesProjectSupportDistanceFields` do jogo lê a cada chamada), descarta o
  distance field de cada malha ao carregar
  (`r.StaticMesh.StripDistanceFieldDataDuringLoad = 1`) e fecha os ramos que
  preparam a cena por conta própria (`r.DistanceFieldShadowing`,
  `r.AOGlobalDistanceField`, `r.CapsuleIndirectShadows`). A chave
  `bUseDistanceFields` do `Switch2Engine.ini` não serve: o RHI do jogo a
  copia para `r.DistanceFields`, que essa verificação não lê. As texturas da
  simulação de partículas na GPU caem para 512×512
  (`fx.GPUSimulationTextureSizeX/Y`). A ferramenta também impede
  que pacotes carreguem (`utoc` e `block` no `cvars.ini`): o leitor de
  IoStore (`tools/shaders/o2n_iostore.py`) passa a ler o índice de diretórios
  da tabela, e o tipo do chunk de dados de cada pacote bloqueado vira 0 no
  pacote de sobreposição, de modo que a busca na tabela não o acha mais.
  Só isso não basta: o carregador do jogo (AsyncLoading2) tira a lista de
  imports de cada pacote do registro de pacotes do contêiner (o container
  header, chunk de tipo 6) e os pede antes de ler o próprio pacote, então
  nas rodadas 14 e 15 o que os pacotes bloqueados importavam continuou
  carregando. Por isso cada pacote bloqueado também sai do registro: o ID
  dele no array `PackageIds` vira o vizinho livre (+1, ou −1 se +1 já existe
  ou desordena o array), e o jogo, que monta uma tabela hash com esses IDs,
  deixa de achá-lo. O registro do Orbitals fica em blocos sem compressão;
  `Container.raw_ranges` (`tools/shaders/o2n_iostore.py`) diz onde ficam
  esses bytes em cada partição do `.ucas`. Todas as mudanças cabem em duas
  faixas do pacote de sobreposição (uma na tabela, uma no `.ucas`), e a linha
  `block =` pode se repetir. No Orbitals ficam bloqueados 358 pacotes: o
  `DA_CinematicDebug`, a lista de cinemáticas do menu de debug; três níveis
  da arena do Togen, que importam as mesmas 60 LevelSequences; e os níveis
  das outras regiões, que os level sets pedem. Juntos, uns 460 MiB da carga
  da partida. Bloquear também as 13 salas de minigame da nave (rodada 18),
  que vêm por streaming com o level set do interior da nave e que nenhum
  pacote importa, deixou a carga parada para sempre, sem erro: as leituras
  pararam e a partida esperou essas salas. Elas voltaram. Testes em `tests/test_cvarpack.py` e `tests/test_iostore.py`,
  com um pak e uma tabela montados no próprio teste.
- **Ferramenta de cvars, texturas pela metade (`shrink =`, novo):** mesmo
  sem as salas e as regiões, a partida enchia a memória do jogo, e cerca de
  330 MiB do que ficava vivo eram texturas de interface. Cada uma é um
  UTexture2D com um só nível BGRA8 sem compressão, de até 4096×4096, gravado
  dentro do próprio export (bulk data inline), já no layout em blocos do
  Switch 2. O jogo cria a textura com o tamanho do nível e copia o nível
  inteiro na memória de GPU dela. `tools/host/o2n_texshrink.py` lê e valida
  o pacote Zen, desfaz o layout em blocos, reduz pela metade (média de 2×2
  em luz linear quando a textura é sRGB, igual à `o2n_half_fill` do
  runtime), refaz o layout com a altura de bloco que o cooker daria ao
  tamanho novo e corrige os campos de tamanho: o do export no mapa de
  exports, o do bulk data, o SkipOffset, o ExtData e as dimensões do nível.
  As dimensões da textura (as da PlatformData) ficam cheias: o RHI do jogo
  tira o tamanho do nível (`FTexture2DResource::CreateTexture`), e a
  interface, que lê as da PlatformData, continua desenhando no mesmo
  tamanho.
  Não dá para comprimir em Oodle no PC sem a biblioteca, e sem compressão o
  pacote novo não cabe. Mas o leitor de IoStore do jogo também descomprime
  Zlib (`FCompression::UncompressMemory`), e a tabela só tem o nome
  "Oodle", em 32 bytes. Como o leitor lê os nomes com Count × Length, a
  ferramenta grava Count 2 e Length 16, com "Oodle" e "Zlib" nos mesmos 32
  bytes: a tabela não muda de tamanho e o método 1 continua sendo Oodle.
  Cada bloco novo vira Zlib, ou repete os bytes de um bloco Oodle antigo de
  mesmo conteúdo. Os blocos ficam no espaço dos blocos antigos do pacote no
  `.ucas`, e o span e as entradas de bloco do chunk mudam na tabela. No
  Orbitals, as 146 texturas usam cerca de 59 dos 162 MiB que ocupavam.
  Antes de gravar, a ferramenta relê cada chunk pela tabela corrigida e
  confere que os outros chunks não mudaram. Todas as mudanças da tabela
  saem numa faixa só, e a ferramenta para com erro se o pacote passar das
  256 faixas que o runtime aceita.
  `o2n_iostore.Container` passou a ler blocos Zlib, o comprimento dos nomes
  de método e um overlay de bytes, para conferir a própria saída. Os hashes
  por chunk da tabela ficam desatualizados, mas o jogo só os confere no
  download sob demanda, que o Orbitals não usa.
  Testes em `tests/test_texshrink.py`, `tests/test_cvarpack.py` e
  `tests/test_iostore.py`, com texturas pequenas e contêineres montados no
  próprio teste.
- **Runtime, lista de shaders faltando:** no original, o
  `shaders-missing.txt` só era aberto (e esvaziado) quando o primeiro shader
  faltava, então uma rodada sem faltas deixava a lista de uma rodada
  anterior. Agora ele é esvaziado quando o pacote de shaders é aberto
  (`pack_open` em `src/runtime/nvn_dk.c`).
- **Runtime, texturas de interface pela metade:** com
  `texture_half_unmipped = on` no `game.ini` (padrão off), as texturas 2D
  de cor de um nível, com 8 bits por canal e 2048 pixels ou mais no lado
  maior, que o jogo preenche num pool de shaders antes de criá-las ficam
  com metade da resolução. A CPU monta a média 2x2 direto dos dados no
  tiling do Switch 2, numa imagem do runtime, e a memória do tamanho cheio
  é devolvida pelo mesmo caminho do `texture_size` (`tex_half` em
  `src/runtime/nvn.c`; `half_take`, `half_copy` e `chunks_drop` em
  `src/runtime/nvn_dk.c`; `src/runtime/texhalf.c`). O jogo continua vendo
  o tamanho original, e as cópias com essas texturas são escaladas. Um
  autoteste no boot (`half_test` em `src/runtime/nvn_selftest.c`) confere
  as médias e a devolução e, se falhar, desliga o recurso naquela
  execução. O log de memória e o censo de texturas mostram quantas
  texturas foram reduzidas e quantos MiB voltaram. No Orbitals a chave fica
  desligada: o jogo escreve dados novos nessas texturas depois de criá-las
  (na rodada 13, toda a memória devolvida das 19 texturas reduzidas voltou a
  ser mapeada, com outros dados), então as imagens pela metade ficam velhas
  e a memória não volta.
- **Runtime, diagnóstico das texturas pela metade:** o log diz por que uma
  textura elegível ao `texture_half_unmipped` ficou no tamanho cheio
  (layout, pool com cache de CPU, armazenamento que não pode ser devolvido,
  não mapeado inteiro, sem dados ainda, já convertida, sem memória). Na
  redução, o runtime guarda a assinatura de 8 chunks do armazenamento; quando
  parte do que foi devolvido volta a ser mapeada, as primeiras 4 texturas
  ganham uma linha dizendo se o pool ainda existe e se esses chunks têm os
  dados de antes, zeros ou outros dados (`half_touch_log` em
  `src/runtime/nvn_dk.c`). Uma tentativa de ler o armazenamento inteiro
  quando os primeiros 4 KiB são zero (para converter e reduzir atlas com o
  canto transparente) foi desfeita: no Orbitals, a rodada em que ela entrou
  foi a primeira com os retratos da seleção de personagens quebrados.
- **Runtime, dados escritos nas texturas depois de criadas:** o jogo escreve
  dados novos, no tiling do Switch 2, em texturas de pools visíveis para a
  CPU depois do `nvnTextureInitialize`, e nunca dá flush (no Switch 2 o
  flush não é preciso). Nem a conversão no init nem a do flush pegavam esses
  dados: no Orbitals, são os retratos listrados da seleção de personagens.
  Agora o runtime guarda uma marca de cada página de 4 KiB das texturas
  candidatas (as mesmas do `raw_init` e do `raw_flush`). No envio à GPU, no
  máximo a cada 8 ms, ele olha a assinatura de 32 candidatas em rodízio e
  128 páginas paradas. Uma página que mudou e leu igual em duas varreduras
  seguidas é convertida, até 1 MiB por varredura, e em seguida os caches de
  textura e L2 da GPU são invalidados (`o2n_nvn_raw_sweep` em
  `src/runtime/nvn.c`, chamada em `submit` de `src/runtime/nvn_dk.c`). A
  textura convertida ganha marca nova, como se tivesse sido convertida no
  init, para que um flush ou uma textura refeita por cima não a troquem de
  volta. Não são vigiadas as texturas de imagem (escritas por shader) e de
  vídeo, as candidatas sobre armazenamento em que a GPU escreve (render
  target, cópia, clear, resolve) e as texturas dos quadros de filme que o
  runtime escreve. Um autoteste no boot (`rawlate_test` em
  `src/runtime/nvn_selftest.c`) escreve dados depois do init sem flush, de
  novo, em parte e sobre dados convertidos no init, e confere a conversão;
  se falhar, a varredura fica desligada naquela execução. O log mostra as
  conversões, o tempo das varreduras e as candidatas não vigiadas.
  Desde a rodada 20 o log também conta as páginas trocadas uma segunda vez
  num envio, que é o sinal de uma página escrita pela metade convertida
  cedo demais. As 32 primeiras saem numa linha cada, com a textura, a
  página e o tempo desde a troca anterior. As 16 primeiras vigias
  interrompidas por uma escrita da GPU ou por uma textura por cima também
  saem numa linha cada, e o resumo da varredura sai a cada linha de status
  em que um contador mudou. A conta das páginas fica em funções puras
  (`include/o2n/rawpage.h`, `src/common/rawpage.c`), testadas no
  computador por `tests/test_rawpage.py` com o harness `tests/c/rawpage.c`;
  a memória é fixa, sem alocação na varredura.
- **Runtime, dump de draws (`drawdump.txt`):** o dump passa a levar os
  storage buffers que um shader acha por descritores num uniform buffer
  (tipo de memória 9, `DD_MEM_SSBO_DESC`, até 256 KiB cada, com a binding
  e o estágio no campo de índice), os 16 primeiros bytes dos streams de
  vértice de stride 0 e as texturas de fragmento cujo handle vem de um
  uniform buffer, que agora também são lidas de volta (`dd_desc_sbufs` e
  `dd_record` em `src/runtime/nvn_dk.c`). No Orbitals, é o que falta para
  conferir no PC os dados de instância do GPUScene que o fundo do menu lê.
  Como a CPU lê esses buffers antes de a GPU rodar o quadro, cada um também
  é copiado pela GPU no ponto da lista em que a draw ou o dispatch o lê (até
  8 MiB e 512 cópias por dump, uma por buffer entre dois dispatches ou
  barreiras) e gravado no fim, depois de a GPU parar (registro de tag 5,
  `dd_gpu_copy` e `dd_gpu_out`). Os dispatches passam a levar os uniform
  buffers, storage buffers e buffers por descritores do estágio de compute.
  Para dois shaders de compute do Orbitals (o que monta os InstanceIds do
  fundo do menu e o que zera as contagens antes dele), o dump grava, de cada
  textura ou imagem que o shader acha por handle num uniform buffer, a
  entrada do registro, o formato, a largura, o pool, o endereço e as 8
  palavras do descritor (registro de tag 6), no dispatch e na primeira draw
  depois dele, e copia pela GPU até 64 KiB do buffer de cada uma
  (`dd_c2_dispatch` e `dd_c2_draw`). É uma captura de diagnóstico, com as
  chaves dos shaders fixas no código, para tirar quando a causa for achada.
- **Runtime, texturas por tipo:** a lista das maiores texturas ganhou uma
  linha que soma as vivas por tipo: 2D de um nível que o jogo preenche
  (interface), 2D de um nível que ele renderiza, profundidade, 2D com
  mipmaps, comprimidas em blocos e o resto (3D, arrays, cubos,
  multisample) (`top_class_log` em `src/runtime/nvn_dk.c`).
- **Shaders, atributos de vértice acima de 15:** o uam só aceita as posições
  0 a 15 para entradas de vértice, e o tradutor usa a posição do atributo do
  jogo, que vai até 31. Esses shaders não compilavam. Agora o build move
  cada entrada acima de 15 para a menor posição livre abaixo de 16 e grava
  os pares no `.json` do shader (`remap_attrs` em
  `tools/shaders/o2n_shbuild.py`). O pacote leva os pares numa flag nova da
  entrada (`O2N_PACK_ATTR_REMAP` em `include/o2n/nvn_pack.h`, escritos por
  `tools/host/o2n_shpack.py`), e o runtime liga o atributo do jogo na
  posição nova enquanto esse shader está ligado (`vattrib_bind` e
  `vremap_set` em `src/runtime/nvn_dk.c`). Os pares `{atributo, posição}`
  vêm depois dos registros do banco 2, antes do alinhamento a 8, e a
  contagem fica no byte que era reservado (`nremap`, até 16 pares, só em
  shaders de vértice). Pacotes antigos continuam valendo: esse byte era
  sempre 0.
- **Runtime, memória fora do jogo:** no Orbitals a partida para porque o
  jogo fica sem memória, então o runtime e o NSP passam a ocupar menos:
  - a área de stubs de cada módulo tem o tamanho que o rewrite vai usar. O
    original reservava 24 palavras por instrução atômica, e o rewrite usava
    menos da metade (no `main` do Orbitals, 17 MiB reservados e 7 usados).
    Agora `o2n_rewrite_stub_words` (`src/runtime/rewrite.c`) emite o stub
    num buffer de teste e devolve o tamanho dele, mais a palavra de
    alinhamento de cada `svc`; se a emissão de teste falhar, fica o limite
    antigo. O teste `tests/test_rewrite_words.py` compila o `rewrite.c` no
    computador, com o harness `tests/c/rewrite_words.c`, e confere a
    estimativa contra o que o rewrite usa;
  - o heap do runtime (`O2N_LAUNCHER_HEAP` em `include/o2n/loader.h`) cai de
    80 para 64 MiB: no Orbitals o pico foi de 44 a 47 MiB, já com os 24 MiB
    da memória de transferência do driver da GPU. Esse pico não conta o
    boot: o original lia cada arquivo de módulo inteiro com `malloc`, e o
    `main` do Orbitals tem 77 MiB, então com 64 MiB o boot falhava com
    "cannot read .../exefs/main". Agora o boot lê cada arquivo no extra do
    heap, logo depois das imagens dos módulos (`o2n_layout_load_extra` em
    `src/runtime/layout.c`, `read_file_to` em `src/runtime/boot.c`), e
    devolve essa área quando o layout final (áreas de patch e pilha) ajusta
    o heap, que agora também pode encolher. O teste
    `tests/test_layout_load.py` compila o `layout.c` no computador, com o
    harness `tests/c/layout_load.c`, e confere que a área do arquivo fica
    depois de todas as imagens e cabe no extra;
  - a arena da GPU cresce de 2 em 2 MiB em vez de 8 em 8 (`GPU_ARENA_STEP`
    em `src/runtime/nvn_dk.c`). O anel de comandos da primeira fila também
    caiu de 16 para 8 MiB (`RING_SLICES`), mas voltou a 16 na rodada 20: na
    partida o Orbitals gera uns 16 MiB de comandos por quadro, e com 8 MiB o
    serviço gráfico esperava de 97 a 144 ms pela GPU um quadro sim, outro
    não. O anel sai do heap do runtime, que chegou no máximo a 43,8 dos
    64 MiB, e não da memória do jogo;
  - chave nova de título `system_resource_mib` no `profile.ini`
    (`scripts/pack-game.py`, `scripts/o2n_profile.py`, `docs/profile.md`):
    a memória do kernel para as tabelas de páginas do jogo, que sai da
    memória que o jogo pode mapear. O padrão continua 48 MiB, o do
    `config/game.npdm.json`; o Orbitals usou no máximo 7 e pede 24. Testes em
    `tests/test_pack_npdm.py` e `tests/test_profiles.py`.
- **Orbitals, trava logo depois da abertura (rodada 20, novo):** na rodada
  19 a partida carregou, o vídeo de abertura tocou e o jogo congelou no
  quadro 4071, com a GPU parada. O relatório de trava (`src/runtime/stall.c`)
  mostrou um impasse entre tarefas do próprio UE. Uma tarefa de visibilidade
  pede o resultado de uma consulta de oclusão e espera por ele
  (`GetRenderQueryResult` do NVN2RHI com bWait). A consulta ainda não tinha
  sido enviada pela thread do RHI, então o NVN2RHI esvazia a thread do RHI a
  partir dessa tarefa (`ImmediateFlush`) e espera a última tarefa dela. Essa
  tarefa depende do quadro de que a própria tarefa de visibilidade faz
  parte, e a thread do jogo espera esse quadro. A 7 fps a thread do RHI
  fica para trás, e o caso que no Switch 2 é raro passa a acontecer. O
  patch `games/orbitals/patches/render-query.ini` (opção `render_query`,
  ligada) faz a consulta ainda não enviada responder "não pronta", que o UE
  trata como visível; consultas já enviadas continuam esperando como antes.
- **Orbitals, desempenho na partida (rodada 20, novo):** a partida rodava a
  7 fps com a GPU ocupada o quadro todo. O `cvars.ini` passa a usar uma
  cascata de sombra em vez de duas, menos sombras de objetos pequenos e
  distantes, nenhum SSAO, metade da distância das luzes, 60% da distância de
  desenho e níveis de detalhe das malhas mais cedo (o dobro no dock, o
  triplo no portátil).
- **Orbitals, saída em 1280×720 (rodada 21, novo):** o perfil base do
  Switch 2 põe `r.setres=1920x1080`, e só a cena era menor (de 640×360 a
  960×540, pelas porcentagens da resolução dinâmica). O pós-processamento,
  a interface e a janela rodavam em 1080p, e o runtime ainda reduzia a
  imagem para a tela de 720p. O `cvars.ini` passa a pôr `r.SetRes =
  1280x720`, e as porcentagens vão para 50 a 75, de modo que a cena continua
  de 640×360 a 960×540.
- **Orbitals, LOD das malhas na partida (rodada 23, novo):** a partida em
  tela dividida rodava a 11–16 fps, com a GPU ocupada 63–74 ms por quadro e
  presa em geometria: uns 3 milhões de triângulos por quadro para duas vistas
  de 320×360, e cada malha opaca desenhada duas vezes, no prepass de
  profundidade e no base pass (os decais em DBuffer do projeto forçam o
  prepass completo). O Switch 2 cozinha sem Nanite
  (`r.Nanite.ProjectEnabled=0`), e a maior parte das malhas estáticas do
  nível tem de três a cinco LODs (os grupos de `[StaticMeshLODSettings]` do
  projeto); as dos jogadores e dos NPCs têm um só. O `cvars.ini` passa a
  trocar o LOD das malhas estáticas a um sexto da distância no dock e a um
  oitavo no portátil (`r.StaticMeshLODDistanceScale` de 2 e 3 para 6 e 8) e
  leva as malhas esqueléticas que têm LODs um nível abaixo
  (`r.SkeletalMeshLODBias = 1`). O ini novo não cabia mais nos dois layouts
  do editor: o `room` ganhou o `af.res`, os dados do ICU para africâner, que
  vêm logo depois deles no `.pak` e que o ICU só abre para essa localidade.
- **Orbitals, geometria na partida (rodada 26, novo):** os decais em DBuffer
  forçam o prepass de profundidade de toda malha opaca. Na rodada 25, com
  `r.DBuffer = 0` e `r.EarlyZPass = 0`, a GPU da partida caiu de 62–65 para
  55 ms por quadro (dois resumos da rodada 24 contra um da 25): o
  prepass custava de 3 a 4,5 ms, 2,4 deles no vertex shader dos NPCs, e o
  base pass cresceu de 1,5 a 3 ms sombreando pixels escondidos. Os modos 1
  (só os oclusores estáticos grandes) e 2 (também os mascarados) devolvem
  trabalho de vértice, que é o gargalo, para ganhar no máximo esses 1,5 a
  3 ms, e nenhum foi medido; o `cvars.ini` adota o 0. Cerca de cem draws por
  quadro dos NPCs (vertex shader `c35bbfda`, o mais caro por vértice, uns
  22 ns) não sombreiam nenhum pixel nem sem prepass e custam de 4,9 a 5,6 ms.
  O `r.MinScreenBoundsRadius.Experimental = 0.005` tira da vista principal o
  que tem esfera envolvente com raio abaixo de 0,5% da largura da vista (1,6
  pixel em 320); no binário ele é lido no frustum cull da vista principal,
  depois do teste de "sempre visível". O `r.ViewDistanceScale` vai de 0,6
  para 0,5. Entram também, a pedido da análise de CPU,
  `fx.Niagara.QualityLevel = 0` (a plataforma já permite os níveis 0 e 1)
  e `tick.AllowBatchedTicks = 1`; o `a.URO.ForceAnimRate` ficou de fora, porque
  a animação engasgaria. Nenhum desses cvars muda permutação de shader: os
  shaders cozidos continuam valendo. Ficaram de fora o `r.HZBOcclusion` (as
  caixas de consulta custam de 0,5 a 0,65 ms por quadro, e o HZB descarta
  menos) e o custom depth (contornos dos jogadores, uns 1,4 ms). Testado em
  `tests/test_profiles.py`.
- **Orbitals, jogador cinza no espaço (rodada 26, novo):** no voo até a
  nave ("Embarque na sua nave"), o jogador aparecia cinza e iluminado, ou
  preto na sombra, sem cor e sem contorno; na rodada 23 aparecia certo. No
  momento em que o traje espacial entra em cena, a rodada 26 carrega, junto
  com os shaders do traje (`MI_CHR_*_Spacesuit_*`) e das linhas de contorno
  (`MI_CHR_*_Spacesuit_Lines`), um vertex e um pixel shader do material
  padrão do motor (`WorldGridMaterial` e `DefaultMaterial`), que a rodada 23
  nunca carregou. As malhas `SK_CHR_Spacesuit_Maki` e `SK_CHR_Spacesuit_Omura`
  têm um LOD 1 que o jogo nunca desenha (tamanho de tela 0): uma seção só,
  com todas as peças, ligada ao slot `Default_Material`, que não tem
  material. O LOD 0 tem 13 seções, e uma delas é a das linhas. O
  `r.SkeletalMeshLODBias = 1` da rodada 23 soma um nível ao LOD de toda
  malha esquelética e por isso desenhava o traje no LOD 1, com o material
  padrão. Ao contrário do que diz a entrada da rodada 23, jogadores e NPCs
  têm LODs. O LOD 1 dos NPCs e das criaturas entra com tamanho de tela
  0,075. O do `SK_CHR_Omura`, das ferramentas e das naves dos jogadores tem
  tamanho 0, e o da `SK_PlayershipDeluxe_01` tem até mais triângulos que o
  LOD 0. O `cvars.ini` troca o viés por `r.SkeletalMeshLODRadiusScale =
  0.25`, a menor escala que o binário aceita (ele limita o valor a 0,25..1).
  O LOD passa a sair do tamanho de tela, calculado com um quarto do raio:
  NPCs e criaturas passam ao LOD 1 a quatro vezes a distância, e um LOD de
  tamanho 0 nunca é escolhido. Testado em `tests/test_profiles.py`.
- **Runtime, log da partida lenta (rodada 20, novo):** a linha de cada
  quadro de 100 ms ou mais só saía para os 16 primeiros de cada resumo de
  600 quadros, e o resumo só sai no fim dos 600 ou quando o jogo vai para a
  HOME. A 7 fps, a partida da rodada 19 ficou sem nenhuma linha depois do
  quadro 3621. Agora também sai a linha de cada quadro lento de número
  múltiplo de 30 (`FP_HITCH_EVERY` em `src/runtime/nvn_dk.c`), e o primeiro
  relatório de trava escreve o resumo dos quadros desde o último
  (`o2n_nvn_window_flush`, chamada em `report` de `src/runtime/stall.c`).
- **Runtime, texturas do Glitch capture (rodada 21, novo):** no fim do dump
  de draws, o original lia de volta primeiro as texturas pequenas e depois
  as usadas por último, até 48 MiB. No menu do Orbitals, as texturas
  grandes de material gastavam a cota antes do G-buffer e da máscara de
  sombra, justamente o que mostra por que a geometria opaca sai preta.
  Agora vêm primeiro os alvos em que as draws do dump desenharam, depois as
  pequenas e depois as grandes, até 96 MiB; o cabeçalho de cada textura
  ganha a flag 16 para "desenhada pelo dump" (`dd_tex_add` e `dd_texels` em
  `src/runtime/nvn_dk.c`). O comentário herdado de `dd_texels` ainda
  descreve a ordem antiga.
- **Runtime, CPU das chamadas NVN nas threads do jogo (rodada 28, novo):**
  na partida da rodada 26 (quadros 11401–12000), as threads do jogo
  esperavam 39,2 ms por quadro, somadas, em chamadas ao serviço que não são
  da GPU, e o serviço passava 29,9 ms por quadro dentro de `NC_SYNC_POLL`.
  Todos os syncs do Orbitals são cercados no command buffer
  (`nvnCommandBufferFenceSync`), e a espera de `sync_wait` em
  `src/runtime/nvn.c` para eles era uma fatia de até 2 ms de
  `dkFenceWait` no serviço, com a caixa de correio presa: os cerca de 206
  `nvnTextureInitialize` síncronos por quadro (o censo de texturas sobe uns
  107 mil em 522 quadros; quase todos texel buffers) e o replay dos submits
  enfileirados esperavam atrás dela (as lacunas da GPU entre submits somavam
  7,6 ms por quadro). Três mudanças:
  - A primeira consulta de uma espera com prazo num sync cercado no command
    buffer continua sendo uma chamada ao serviço, na vez dela (depois do
    trabalho enfileirado antes), mas por `sync_poll_pair`: ela roda
    `o2n_nvn_service` e, se a fence ainda não passou, lê no próprio serviço
    o par semáforo e valor da fence (`o2n_dk_fence_semaphore`, sem corrida
    com um submit que a preencha de novo). O resto da espera é da thread que
    espera, como `sync_wait_here` já fazia com as fences de fila: gira
    `SYNC_SPIN_NS` e depois olha o semáforo a cada `SYNC_LOOK_NS`, um passo
    de prioridade acima, até o prazo (`sync_wait_own`, com o laço em
    `include/o2n/fencewait.h`). Ao passar, o serviço converte os timestamps
    antes de o jogo lê-los, como `NC_SYNC_POLL` fazia (`ts_settle`, tirado
    de `sync_wait_here`), em qualquer `gpu_timestamps`. Ficam como antes as
    esperas sem prazo, as de `gpu_sync_ahead` e as de syncs sem fence de
    command buffer. Esse caminho chama `o2n_dk_fence_semaphore` a partir do
    `nvn.c` (no serviço); o comentário herdado do topo do arquivo não cita
    essa função. Na linha "service calls that waited for queued work" do
    resumo, essas primeiras consultas passam a contar como "other".
  - `src/runtime/gfx.c` deixa de fazer SVC quando ninguém dorme: a
    campainha do serviço só chama `svcSignalToAddress` se o serviço está em
    `o2n_gfx_wait_bell`; a caixa de correio usa um lock de três estados
    (livre, preso, preso com espera) e só acorda no unlock se alguém
    espera; e a resposta (`o2n_gfx_serve_done`) só acorda quem chamou se ele
    já saiu do giro de `CALL_SPIN_NS` e dorme. Os passos ficam em
    `include/o2n/waitword.h`. Antes, cada chamada ao serviço custava duas
    SVCs na thread do jogo e uma no serviço, e cada trabalho enfileirado uma
    na thread do jogo, mesmo com o serviço ocupado.
    Na primeira versão desse lock, quem acordava tentava pegar a caixa de
    novo como "livre para preso" (0 para 1) e apagava a marca de espera:
    ao soltar, ninguém era acordado e a próxima thread na fila dormia para
    sempre. No console, o jogo ficava em tela preta no boot, com uma thread
    do jogo parada em `lock_mailbox` e o serviço sem trabalho. Agora o
    laço fica em `o2n_ww_lock` (`waitword.h`): depois de acordar, só pega
    a caixa trocando para 2, como o `post_lock` do `nvn.c`, e o `gfx.c` e o
    teste usam a mesma função.
  - Um contador fica ligado: a cada 600 apresentações, linhas `NVN CPU:` no
    log (`np_report`, chamado de `nvnQueuePresentTexture`) com o tempo das
    threads do jogo em 85 pontos de entrada, em 12 grupos (binds, draws,
    estado e cópias, push constants, gravação, submits, fences e syncs,
    esperas, criação e fim de texturas, registros, buffers), medido em uma
    chamada a cada 16 pelos bits baixos do contador do sistema; o tempo e a
    contagem de cada chamada ao serviço por operação (as cinco mais caras);
    o tempo e a contagem do que é enfileirado por tipo; as esperas da
    própria thread no semáforo, com as olhadas; e quantas criações de
    textura repetem exatamente uma textura finalizada antes (uma tabela de
    1024 entradas por hash do registro), para saber se valeria guardar o
    slot em vez de criar e destruir a cada quadro.

  Testado por `tests/test_fencewait.py` (relógio falso: giro, olhadas,
  prazo, volta do contador de 32 bits) e `tests/test_waitword.py` (threads
  reais com uma futex emulada que, como o console, acorda uma só thread
  quando o unlock pede uma, seis threads disputando a caixa e um vigia que
  falha se nada anda por 3 s: nenhum aviso se perde e as SVCs só são
  feitas para quem dorme). Ficaram de fora, porque mexem no `nvn_dk.c` ou
  no formato dos registros: criar a textura na thread do jogo com o slot
  reservado ali e o `NC_TEX_INIT` enfileirado; publicar o semáforo da fence
  de command buffer no replay, para a thread do jogo responder também as
  consultas sem prazo; e a memória de comandos com mapeamento cacheado para
  a CPU (o replay lê os registros de memória sem cache).
- **`tools/host/o2n_drawdump.py`, novo:** lê o `draw-dump.bin` no
  computador: os registros em texto (`records`) e as texturas lidas de
  volta (`textures`), em PNG nos formatos de cor (os HDR com tone mapping),
  em DDS nos comprimidos em blocos e em bytes crus no resto. Testado por
  `tests/test_drawdump.py` com dumps montados no teste.
- **uam, atômicas de imagem (rodada 21, novo):** o uam do deko3d passa o
  handle de uma imagem ligada como imediato em todas as instruções de
  superfície. No SULD e no SUST esse formato existe; no SUATOM, não: o
  opcode `0xea7` com o bit 51 ligado não é instrução do Maxwell, e o
  compare-and-swap caía na forma ligada com os campos nos bits errados. As
  lanes que chegavam nele sumiam sem erro no canal e nada depois dele no
  shader rodava. No Orbitals, o compute que monta os InstanceIds da GPU
  Scene (`3ad46f6159bdf982`) não escrevia nada, e as draws do base pass liam
  IDs de instância fora da faixa: a geometria opaca saía preta. Agora toda
  atômica de imagem carrega o handle do banco do driver num registrador
  (SUATOM com o handle em Rc, como no nouveau do Mesa), em
  `processSurfaceCoordsGM107` de
  `mesa-imported/codegen/nv50_ir_lowering_nvc0.cpp`
  (`tools/shaders/uam/o2n-uam.patch`). A versão nova (`fe581f699edf5ca4`)
  entra em `tools/shaders/uam/changes.json` com a regra `imageAtomic`; os
  outros shaders compilam igual. Testado por `tests/test_uam_suatom.py`,
  que compila shaders montados no teste e confere a codificação.
- **Shaders, vertex shaders da partida mais curtos (rodada 26, novo):** na
  partida em tela dividida a GPU fica presa em vértices (base pass de 22 ms
  por quadro com pixels quase nenhum). Os vertex shaders mais caros são os
  de skinning de 8 ossos (`c35bbfda8a0a8de3` no base pass e
  `3921fb0a2c8de359` só de profundidade, com o mesmo código de skinning:
  84 e 85 registradores, 20 warps por SM) e os de malha estática com busca
  manual de vértices (`704c8e371fcc4ba2`, 45 registradores). Duas sobras da
  tradução custavam de 14 a 22% das instruções deles:
  - O UE5 indexa os dados de instância com `SHF.L.U32.HI` e `SHF.R.U32.HI`
    com uma palavra zero e o deslocamento já em `& 31`. O tradutor emitia o
    funil de 64 bits inteiro, com `min(s, 32)` e três selects, que o Mesa
    vira em desvios: de 52 a 69 instruções por shader. A `Simplification`
    (`third_party/ryujinx-shader`) agora sabe o teto de um valor (constante,
    `&` ou `min` com constante, deslocamento à direita por constante) e tira
    o `min` e o `<` que ele já cumpre, além de `0 << s`, `c ? x : x` e
    `s == 0 ? a : a << s`. Sobra um deslocamento só. Testado pelo autoteste
    do tradutor (`tools/shaders/xlate/ShiftRangeTest.cs`): um shader Ampere
    montado no teste e 20000 casos aleatórios das regras, conferidos valor a
    valor.
  - Cada palavra de um `LDG.128` do jogo vira uma leitura de buffer à parte
    (`data[(x + 4) >> 2]`), e o uam montava o endereço de 64 bits de cada
    uma: `and`, `add` com carry e `addx` por palavra. O passo novo
    `GlobalOffsetFold` do uam (`nv50_ir_peephole.cpp`, depois do
    `MemoryOpt`) faz as leituras de um mesmo buffer no mesmo bloco, cujos
    endereços diferem por uma constante, usarem o endereço da primeira, com
    a diferença no offset do LDG (24 bits). Elas continuam de 32 bits: o
    runtime liga os buffers no endereço do jogo, que pode ter só 4 bytes de
    alinhamento. Nos shaders acima, 19 cálculos de endereço viram 8. A
    versão nova (`cdb4dd248191fb5a`) entra em `changes.json` com a regra
    `std[0-9]+\) buffer` (só shaders com storage buffer têm leituras
    globais). Testado por `tests/test_uam_buffer_offsets.py`.

  Instruções depois da alocação (registradores iguais): `c35bbfda` de 710
  para 607, `3921fb0a` de 526 para 423, `704c8e37` de 474 para 371,
  `dfa1f8cf` de 635 para 532, `d20bc822` de 700 para 597 e `3abb8d67` de
  474 para 371; o `75d95642` não muda. Ficaram de fora: limitar
  registradores (`--maxregs` 64 nos de skinning derrama de 48 a 88 acessos
  à memória local) e reordenar as leituras dos ossos. No `3921fb0a`, juntar
  as quatro leituras de cada linha da matriz antes das contas baixa de 84
  para 56 registradores (de 20 para 36 warps), mas espera três latências
  de textura em vez de uma; fica para medir no console.
- **Shaders, efeito de filme da interface mais barato (rodada 28, novo):**
  o material `PP_Film_SlatePostbuffer` (pixel shader `f5fb2ea217468f2e`,
  com o vertex shader do Slate `88b26bd2d0dab9c2`) é desenhado pelo
  `WBP_SlatePostbufferWidget` sobre a tela inteira: lê a cópia da tela
  (`SlatePost0_RT`), desfoca em 3x3 (pesos iguais, em sRGB), soma uma
  halação do vermelho (8 leituras só do canal R a `HalationSize` texels,
  mais a do centro) e o grão de filme (`T_FilmGrain`) com mistura
  "screen", e codifica em sRGB. Na partida da rodada 26 ele custava de 2,2
  a 3,2 ms por quadro. A opção `film_fast`
  (`games/orbitals/patches/film-shader.ini`, ligada por padrão) troca o
  shader por `games/orbitals/custom_shaders/f5fb2ea2f11a0028.glsl`, escrito
  à mão a partir da tradução e com as mesmas ligações:
  - O desfoque sai de 4 leituras bilineares em (±2/3, ±2/3) texel em vez
    de 9 no centro dos texels: cada uma pesa os vizinhos em 1/3 e 2/3, e a
    média das quatro é a caixa 3x3. Vale com passo de 1 texel (vista de
    1000 pixels de largura ou mais), cópia do tamanho da vista
    (`textureSize`) e as quatro leituras dentro da imagem; a borda de 1
    pixel e os outros casos fazem as 9 leituras de antes, então o
    endereçamento da cópia (clamp ou repeat) não muda o resultado.
  - A halação de cada leitura era o `max` de um degrau
    (`(0,9R - T) * 1000`) e de uma rampa (`(0,9R - T + W) / W`); onde o
    degrau passa de 0 a rampa já vale 1, então fica só a rampa, numa `fma`
    saturada.
  - Com `DisplayGamma` 2,2 o expoente de gama do Slate é 1, e a potência
    (3 `lg2` e 3 `ex2`) só roda quando ele não é 1.

  No caminho que roda (uam `cdb4dd248191fb5a`): de 281 para 238
  instruções, de 18 para 14 leituras de textura (mais uma consulta de
  tamanho), de 29 para 20 funções especiais e de 44 para 24 registradores
  (28 no shader todo: de 40 para 64 warps por SM). Esperado: de 0,3 a
  0,6 ms a menos por quadro na partida; falta medir no console. Um modelo
  em Python dos dois shaders (o original transcrito da tradução), com
  filtro bilinear de pesos exatos ou de 8 bits, clamp e repeat, quatro
  imagens (ruído, interface, escura, clara) e quatro conjuntos de
  parâmetros, deu a mesma saída de 8 bits com pesos exatos (só 2 de 255
  mil pixels mudam um nível, por arredondamento); com pesos de 8 bits, 11%
  dos pixels do caminho novo mudam um nível de 255 e 3 de 255 mil mudam
  dois. Testado por
  `tests/test_custom_shaders.py` (toda troca tem a fonte e toda fonte tem
  a troca; as fontes compilam no uam sem memória local nem dados
  constantes; a do filme fica em até 32 registradores) e pelo `write-ini`
  de `tests/test_profiles.py`. Ficaram de fora: um pool de imediatos no
  constbuf1 do uam (protótipo fora do repositório: de 1,6 a 2,8% menos
  instruções na luz diferida `7d5d50be3bfa00f7` e no compute do volume de
  luz `afa288e54978fae5`, registradores iguais; nenhum módulo do pack usa
  o constbuf1, e isso nunca rodou no console), limitar registradores com
  `--maxregs` (derrama: de 44 a 456 acessos à memória local no `7d5d50be`
  entre 80 e 48 registradores, de 377 a 907 no `afa288e5` abaixo de 78) e
  reescrever o skinning de 8 ossos (`c35bbfda8a0a8de3`, 1029 linhas
  traduzidas).
- **Orbitals, som das cutscenes fora de sincronia (rodada 23, novo):** os
  vídeos das cutscenes (Bink 2, 1920×1080 a 24 fps) não têm faixa de som; o
  jogo toca o som num evento à parte. O Bink só deixa pular quadros o vídeo
  que tem som, e num vídeo sem som atrasado ele reinicia o relógio em vez de
  alcançar o tempo. Com o jogo abaixo de 24 fps, o vídeo andava no ritmo do
  jogo (cerca de 22 quadros do vídeo por segundo a 22 fps) e a imagem ficava
  para trás do som. A opção `bink_sync` (`games/orbitals/patches/bink.ini`,
  ligada por padrão) troca três instruções do Bink no `main`: o teste de
  pular quadro deixa passar o vídeo sem som, e o atraso dele pula quadros
  (até quatro seguidos, como no vídeo com som) em vez de reiniciar o
  relógio. Os vídeos com som não mudam. Testado em
  `tests/test_profiles.py`. No console (rodada 24), o vídeo da abertura
  andou a 24 quadros por segundo do começo ao fim, junto com o som.
- **Runtime, som que fica para trás da imagem (rodada 25, novo):** com o
  `bink_sync`, a imagem do vídeo segue o relógio: o SDK do Switch 2 diz que
  o tick anda a 31,25 MHz, o runtime converte o contador na mesma razão, e
  o Bink pula quadros quando atrasa. O som não seguia. O Wwise abre o stream
  de saída com 2048 quadros, e o runtime dava a ele só 2 blocos de 1024
  quadros no `AudioOut` (43 ms). Com a CPU entre 90 e 96%, a thread de som
  do Wwise às vezes acordava depois de o `AudioOut` tocar os dois blocos. O
  `AudioOut` então ficava mudo até o bloco seguinte, e cada silêncio
  empurrava o resto do som para mais tarde, sem volta. O runtime nunca põe
  silêncio nem repete bloco, mas também não recuperava o tempo. Nas rodadas
  24 e 25, as linhas de estado do vídeo vinham a cada 5,05 a 5,10 s (pelos
  carimbos dos quadros), e o jogo entregou 234,5 blocos por intervalo, som
  para 5,0 s: de 98,2 a 99,1% do tempo real. Isso deixa o som de 1,3 a 2,4 s
  atrás da imagem em 135 s de vídeo. Na cena 3D que vem depois (Level
  Sequence no relógio do jogo, não um vídeo), o déficit chega a 10 a 25%.
  Nenhum bloco foi recusado pelo `AudioOut`. O campo 1680 do Bink (atraso
  de 726 ms ou mais) só é lido no caminho dos vídeos com som, que pausa e
  retoma as faixas; para o vídeo da abertura, sem som, ele não faz nada. O
  `AudioSync` do próprio jogo (`Orb.Cutscene.AudioSync.FrameBehind`) só
  adianta o vídeo para o som quando o mundo sai da pausa, e nunca segura a
  imagem. Agora cada stream tem no mínimo 4 blocos (85 ms, 43 ms a mais de
  latência), o que absorve atrasos de até uns 64 ms da thread do Wwise. Para
  o silêncio que sobra, o runtime compara os quadros que o `AudioOut` já
  devolveu tocados com o relógio desde o início do stream. Quando o som fica
  2 blocos ou mais para trás e ainda há 2 blocos na fila, ele descarta
  quadros novos do jogo, dados como escritos, até ficar a menos de 1 bloco.
  Uma parada de mais de 0,5 s entre duas escritas, ou um atraso acima de
  2 s, não é recuperada: o relógio do stream anda junto. A cada 10 s, o log
  mostra quanto o jogo escreveu e o `AudioOut` tocou (em % do tempo real),
  quantas escritas acharam o `AudioOut` vazio, o menor e o maior número de
  blocos na fila, o atraso do som e o total descartado. O
  `CloseOutputStream` mostra os totais (`src/runtime/s2audio_ring.c`, junto
  com o anel de blocos que saiu de `src/runtime/s2audio.c`; testado por
  `tests/test_s2audio.py` e pelo autoteste de boot).
- **Runtime e Orbitals, ajuste fino do som do vídeo da abertura (rodada 27,
  novo):** no log da rodada 26, o vídeo da abertura (5739 quadros a 24 fps,
  239 s) começou por volta de 441970,8 s de uptime e acabou em 442210,0 s.
  Os 330 ms descartados que aparecem no relatório de 441968 s não são do
  vídeo. Eles vieram antes do primeiro quadro, nas paradas de carga dos
  quadros 3331 a 3600 (624 leituras do RomFS, 160 MB em 3,1 s, com até
  40 MiB livres), em que o `AudioOut` ficou mudo uns 370 ms. A recuperação
  acabou antes de o Bink abrir o arquivo, e a imagem ainda não tinha
  começado. Durante o vídeo, o som descartou duas vezes: 11 ms numa parada
  só do Wwise, sem soluço da imagem, e 53 ms no quadro de 138 ms em que o
  Bink pulou o único quadro do vídeo. Nos dois casos, imagem e som seguiram
  o relógio. O que ficava fora do lugar era a sobra da recuperação da
  rodada 25. Ela contava o som tocado em blocos inteiros (21,3 ms), só
  agia com 2 blocos de atraso e parava abaixo de 1, e assim deixava de 0 a
  43 ms de silêncio sem volta. Até o pulo, o som andou de 10 a 23 ms
  (16 ms em média) atrás do relógio; depois, perto de 0. Agora o relógio
  mede o próprio silêncio. O runtime guarda a hora em que o `AudioOut`
  acaba de tocar o que recebeu: cada bloco enviado começa depois dos que
  estão na fila, preso entre n−1 e n blocos à frente do relógio. Ele guarda
  também, a cada consulta, a última vez em que o `AudioOut` ainda tinha
  blocos e a primeira em que estava vazio. Quando um bloco chega com o
  `AudioOut` vazio, o silêncio é o tempo desde esse fim, limitado pelas
  duas consultas. Um silêncio de até 0,5 s fica devido, e um mais longo é
  uma pausa: o relógio anda junto. Com meio bloco (10,7 ms) ou mais devido
  e 2 blocos na fila, o runtime descarta quadros novos até zerar o que
  deve. Acima de 2 s devidos, ele deixa ir. Cada caminho também tem a sua
  demora fixa. No som, com 4 blocos o Wwise mantém a fila cheia, e um
  bloco novo entra atrás de uns 3 (62 ms), mais a demora do `AudioOut`; o
  stream de 2048 quadros do Switch 2 deixa de 21 a 43 ms. Na imagem, o UE
  leva de 2 a 3 quadros de 35 ms (28,4 fps no vídeo) do Bink até a tela,
  uns 5 ms a mais que a 30 fps do Switch 2. Pelo desenho, então, o som
  chega de 15 a 40 ms mais tarde que no jogo original. Mas o Bink só liga
  o relógio de um vídeo depois de decodificar o primeiro quadro, que no
  Switch 1 demora mais, e isso puxa para o outro lado. O log não diz
  quanto, e o sentido fica para o olho. A linha "Movie picture" do app de
  configurações (grupo `bink_at` em `games/orbitals/patches/bink.ini`)
  muda a hora em que o Bink liga esse relógio. O padrão segue o jogo. Em
  "31 ms later", o relógio começa 73 ms depois do primeiro quadro e conta
  a partir dele, não do quadro anterior. O segundo quadro vem 73 ms depois
  do primeiro, em vez de 41,7 ms, e todos os seguintes vêm 31 ms mais
  tarde. Em "31 ms sooner", são 11 ms, e a imagem vem 31 ms mais cedo. A
  troca vale nos três lugares em que o Bink liga o relógio (fim de quadro,
  teste de pulo e espera), e a volta de uma pausa mantém a diferença. O
  probe "movie clock restarts" (`main+0x68fb208`) fica no lugar de uma
  das palavras trocadas na espera e não pode ficar no `game.ini` junto com
  essas escolhas (ele nunca disparou na rodada 26). A cada 10 s, o log do
  stream agora mostra também quanto tempo o `AudioOut` ficou mudo, quanto
  um bloco enviado esperou em média até tocar e o uptime em ms. Depois de
  0,5 s de silêncio (amostras abaixo de 256), o primeiro som escrito sai
  no log com o uptime da escrita e a hora estimada em que toca, até 32
  vezes por stream. Junto com um probe no início do relógio do Bink, isso
  dá a distância entre o começo da imagem e o do som no console. O relógio
  e o detector ficam em `src/runtime/s2audio_ring.c`, testados por
  `tests/test_s2audio.py` e pelo autoteste de boot; a linha de escolhas é
  testada por `tests/test_bink_timing.py`.
- **Runtime, memória dos pools:** o censo de texturas e buffers por pool só
  aparecia no log de jogos com memória preguiçosa. Agora a lista das maiores
  texturas vem com o total de todos os pools (texturas e buffers vivos,
  feitos e liberados) e com o tamanho dos pools NVN vivos por tipo
  (`census_all_log` em `src/runtime/nvn_dk.c`).
- **Runtime, leituras de uniform buffer no replay (rodada 23, novo):** na
  partida o replay levava 30 ms por quadro para uns 32 mil registros. O UE5
  é todo bindless: não há registro de textura, e a cada draw o
  `emit_bindings` refaz o estágio sujo lendo da memória do jogo cada handle
  de textura (`ubo_tex`) e cada descritor de storage buffer (`ubo_desc`) que
  o shader tira do uniform buffer 0. Pelo pacote de shaders e pelo dump da
  rodada 23, são uns 6,8 handles e 2,7 descritores por draw, todos do slot
  0 e nos primeiros 204 bytes dele. Cada um fazia a sua tradução de endereço
  da GPU para a CPU (`gpu_cpu_any`) e a sua leitura, e esses pools são
  mapeados sem cache para a CPU (`gpu_cached_pools uncached`): leituras de
  memória uma atrás da outra. Agora cada shader guarda, ao carregar
  (`sh_ubo0`), quantas palavras do slot 0 os seus bindings leem; com dois
  ou mais, o estágio traduz o endereço uma vez e copia essas palavras de uma
  vez (`ubo_gather`), e `ubo_tex` e `ubo_desc` leem da cópia. Um bloco de
  GPU vivo nunca divide endereço com outro, então a tradução do trecho
  maior dá o mesmo ponteiro que a de cada pedaço; quando ela falha, cada
  binding faz o caminho de antes. As contas de palavras ficaram em
  `o2n_ubo_tex_words` e `o2n_ubo_sbuf_words` (`src/runtime/ubo_tex.c`,
  `ubo_sbuf.c`), testadas por `tests/test_ubo_words.py`: a cópia das
  palavras dá os mesmos handles e descritores que a memória toda, e uma
  palavra a menos não dá. A chave `gpu_ubo_gather = on | off | alternate`
  (ligada por padrão) com `alternate` troca a cada resumo de 600 quadros. No
  console (rodada 24), com ela o replay da partida caiu de 958 para 606 ns
  por registro (25,6 ms por quadro com 26,8 mil registros contra 20,4 ms com
  33,7 mil). O resumo ganhou uma linha com o tempo do replay por tipo
  de registro (um registro em 16 é cronometrado), o dos bindings, o das
  leituras de uniform buffer e o resto do replay fora dos registros. As
  primeiras notas de `ubo_tex` e `ubo_desc` leem a flag antes de trocá-la,
  sem uma troca atômica a cada binding.
- **Runtime, carimbos de tempo empurrados pelas consultas de oclusão
  (rodada 26, novo):** o runtime anota cada relatório de contador numa
  lista de 256 posições: os carimbos de tempo para converter em
  nanossegundos quando o submit acaba, e as contagens de amostras (as
  consultas de oclusão do jogo) só para o resumo. O jogo lê as contagens
  direto da memória que a GPU escreve, e o runtime nunca responde por ele.
  Na partida o jogo pede de 360 a 620 consultas e uns 51 carimbos por
  quadro (980 consultas no vídeo de abertura, que tem a cena por trás), e a
  GPU termina um quadro depois, então a lista vivia cheia de contagens. Um
  carimbo novo empurrava o mais antigo ainda pendente, que ficava em ticks
  para o jogo: até 307 por resumo de 600 quadros nas rodadas 23 a 25, nenhum
  antes de as consultas começarem. As contagens deixadas de fora apareciam como
  "not done in time" (117676 no último resumo da rodada 25), o que parecia
  consulta atrasada para o jogo. Agora, com os carimbos em nanossegundos, as
  contagens deixam livres as últimas 128 posições
  (`o2n_report_admit`, `src/runtime/report_ring.c`), e o resumo chama as
  que ficaram de fora de "not followed". O teste
  `tests/test_report_ring.py` (harness `tests/c/report_ring.c`) simula 600
  quadros da partida: sem a reserva, carimbos se perdem; com ela, nenhum, e
  o resumo ainda segue contagens a cada dois quadros. Nada muda no que o
  UE descarta nem no quanto ele espera.
- **Runtime, barreira de troca de alvos só antes do trabalho (rodada 27,
  novo):** o runtime herdado manda uma barreira `DkBarrier_Fragments` com
  invalidação do cache de texturas em todo `SetRenderTargets` que vem depois
  de um draw sem barreira do jogo no meio (`gpu_target_barrier`, como faz o
  driver do Switch 1). Na partida isso dava de 145 a 224 barreiras por
  quadro. Nos dois quadros inteiros dos dumps das rodadas 23 e 24 (230 e 206
  barreiras), a maior parte não protegia nada: o UE5 divide um passe em
  pedaços de umas 50 draws (cada lista paralela desliga os alvos no fim e a
  seguinte liga os mesmos de novo, 128 e 113 vezes por quadro), e o widget
  da interface desliga os alvos e põe a própria barreira (`0x13`) antes do
  próximo, assim como outros passes logo depois de ligar os alvos novos (67
  e 62 vezes). Agora a barreira fica devida na troca e sai logo antes do
  próximo registro que trabalha (draw, dispatch, cópia, clear, fence, evento,
  descarte ou resolve de alvos), antes de uma barreira do jogo que não espera
  os fragmentos com invalidação de textura ou no fim do submit; some quando
  os mesmos alvos voltam antes de qualquer trabalho (comparados com a vista e
  a geração de cada textura) ou quando uma barreira do jogo que espera e
  invalida as texturas chega antes. Estado, bindings, programas, constantes,
  contadores e esperas não mandam a barreira. A mesma espera vale para o que
  lê os alvos antigos, porque nenhum trabalho passa na frente dela. Simulado
  sobre os dumps, as barreiras caem de 230 para 37 e de 206 para 33 por
  quadro. A decisão fica em `src/common/target_barrier.c`
  (`include/o2n/target_barrier.h`), testada por
  `tests/test_target_barrier.py` (harness `tests/c/target_barrier.c`), que
  confere os padrões dos dumps e, em 2000 sequências aleatórias, que nenhum
  trabalho lê alvos desligados sem barreira desde o draw e que o modo novo
  nunca manda mais barreiras que o antigo. `gpu_target_barrier = every` volta
  ao comportamento herdado (barreira na troca); `on` continua o padrão. O
  resumo de 600 quadros ganhou uma linha com onde as barreiras saíram e
  quantas foram deixadas de fora por motivo. Nas medições de passes, a espera
  passa a cair no primeiro draw do passe novo, não entre os passes.
- **Runtime e Orbitals, threads do som no core 3 (rodada 27, novo):** na
  partida da rodada 26, os cores 0 a 2 ficavam de 87 a 94% ocupados (de 41
  a 55 ms em quadros de 47 a 64 ms), e o core 3 tinha de 19 a 26 ms livres
  por quadro (o resto era a thread do serviço gráfico, uns 13 ms, e os
  serviços do sistema). O som ficava para trás: o jogo escrevia de 85 a 98%
  do tempo real. As threads do Wwise têm nome (`AK::AudioMgr`,
  `AK::BankMgr`, `AK::IOThread`, `AK Audio Sink Wakeup Thread`), mas quase
  não gastam CPU. O mixer manda o trabalho como tarefas de prioridade alta
  do UE (`WwiseSoundEngine Audio Processing Job`, em `main+0x41f4040`), que
  rodam nos dois foreground workers (`Foreground Worker #N`, prioridade 45
  do kernel, de 19 a 21 ms por quadro cada). Eles ficam abaixo da
  GameThread, da RHI, da render thread e dos pools (42 a 44), e o Horizon
  só leva uma thread para outro core quando esse core fica ocioso, sem
  revezar threads da mesma prioridade. A chave nova de perfil
  `core3_threads = <começo do nome>, ...` (até 8 nomes de até 31
  caracteres; linhas somam) dá o core 3, além dos cores que a thread
  pediu, a cada thread do jogo cujo nome começa assim, com a prioridade
  dela, quando `fourth_core` é `on` ou `service`. Uma thread presa a um
  core só fica como está. O runtime acha o campo do nome no
  `nn::os::ThreadType` pela `nn::os::GetThreadNamePointer` do SDK (`ldr
  x0, [x0, #416]; ret`), guarda o `ThreadType` que chega ao
  `CreateThread` e lê o nome no `StartThread` e no `SetThreadCoreMask` (o
  UE e o Wwise dão o nome antes de começar a thread). As prioridades ficam
  como o jogo deu. A thread do serviço gráfico (26) passa na frente de
  qualquer thread do jogo (28 a 59), e as do Wwise (29 a 44) passam na
  frente dos workers (45). Subir os workers os poria acima da GameThread
  nos cores 0 a 2; baixá-los os deixaria atrás dos background workers e
  dos pools. Os background workers (também 45) ficaram de fora: na mesma
  prioridade, um deles no core 3 seguraria o core até bloquear, enquanto o
  worker com a tarefa do som esperaria, e as sobras do core 3 já são
  menores que o que os dois foreground workers pedem. Os serviços do
  sistema de prioridade mais baixa no core 3, de que o serviço gráfico pode
  depender, não podem ficar sem vez. Por isso a thread de alívio, que
  acorda a cada 20 ms, lê o tempo ocioso do core 3; quando ele fica abaixo
  de 5% em 100 ms, o runtime tira o core 3 dessas threads por 20 ms
  (`o2n_core3_guard_step`). O jogo ouve que tem os cores 0 a 2 (`GetInfo`
  `CoreMask`), e um código do `main` (perto de `main+0x6d3cf30`) guarda o
  número do core na TLS e soma contadores num vetor com uma entrada para
  cada um desses cores. Por isso uma thread no core 3 que o jogo não
  prendeu ao core 3 dele agora ouve core 0 do `GetCurrentProcessorNumber`
  (antes, com `fourth_core = on`, as threads que pediam `0x3f` podiam
  ouvir 3). O log dá o nome de cada thread do jogo quando ela começa e, a
  cada 5 s, lista as threads que a chave moveu, com prioridade, cores e
  tempo de CPU, o tempo ocioso do core 3 e quantas vezes ele foi tomado de
  volta; no fim do jogo saem os totais. Sem a chave, só mudam os nomes no
  log e esse número do core. O perfil do Orbitals passa a ter
  `core3_threads = AK, Foreground Worker`. A lista, a máscara, o campo do
  nome e a guarda ficam em `src/common/core3.c` (também no app de
  configurações, que lê o `game.ini`), testados por `tests/test_core3.py`
  (harness `tests/c/core3.c`); o perfil e a validação do `sdftp.py`, por
  `tests/test_profiles.py`.
- **Orbitals, menos GPU por quadro na partida (rodada 28, novo):** no log
  da rodada 26, a GPU da partida ficava ocupada 39 ms por quadro, acima do
  orçamento de 33 ms da resolução dinâmica, que por isso não saía do
  mínimo: cada vista de 320x360 era desenhada em alvos de cena de 960x540,
  do tamanho do máximo (75% de 1280x720). O `cvars.ini` baixa o máximo para
  50% no dock e no portátil, e os alvos passam a 640x360, as duas vistas
  lado a lado: cada limpeza e cópia deles cobre 44% dos pixels de antes
  (limpezas e cópias somavam de 3 a 4,6 ms por quadro, menos de 1 ms delas
  nas cópias de 1280x720 da interface) e ocupa 44% da memória. O mínimo
  desce para 40% (256x288 por vista), o que barateia os passes que escalam
  com os pixels (os materiais de pós-processo do estilo Anime90, a luz
  diferida, o FXAA); o base pass, preso nos vértices, quase não muda. Com
  folga no orçamento, a resolução dinâmica volta a subir até 50%. A luz das
  superfícies translúcidas e das partículas sai de um volume de 32 células
  por lado (o `sg.EffectsQuality = 1` do perfil), e injetar as luzes nele
  (o compute shader `afa288e54978fae5` da biblioteca global, de 8x8x8
  grupos, um dispatch por vista e cascata) custava de 1,4 a 3,3 ms por
  quadro. Com `r.TranslucencyLightingVolumeDim = 16`, o volume tem um
  oitavo das células. No binário, todo leitor do tamanho o limita a
  4..2048 e o leva aos uniforms e ao tamanho dos dispatches: nenhum dos três
  cvars muda permutação de shader nem a escolha de material ou de LOD.
  Ficaram de fora o `r.SetRes` abaixo de 1280x720 (a interface custa uns
  2,2 ms no material `PP_Film_SlatePostbuffer`, mas o caminho da escala até
  a tela não foi verificado), o
  `Slate.CopyBackbufferToSlatePostRenderTargets = 0` (esse material lê a
  cópia), o `r.RHICmdMinDrawsPerParallelCmdList` (não achei no binário quem
  lê o valor), o `r.MinScreenRadiusForLights`
  (as luzes grandes e distantes que ele tiraria cobrem poucos pixels) e mais
  `r.ViewDistanceScale` ou `r.StaticMeshLODDistanceScale` (nenhum log diz
  quantos draws sairiam). Testado em `tests/test_profiles.py`.
- **Runtime, espera de sync sem segurar a thread de serviço e listas mais
  cedo com a GPU parada (rodada 28, novo):** no log da rodada 26 a GPU fica
  parada de 7,6 a 10,7 ms por quadro entre os submits do jogo, e a thread de
  serviço passa de 43 a 57 ms por quadro dentro de chamadas: só 11 a 18 ms
  são replay de submits; o resto, uns 28 a 37 ms, é `NC_SYNC_POLL` parado em
  `dkFenceWait` (em fatias de até 2 ms, `NVN_WAIT_SLICE_NS`), o mesmo número
  das "sync poll 29.9" que os threads do jogo esperam. As syncs que o UE5
  espera são cercadas dentro de command buffers (`nvnCommandBufferFenceSync`,
  `cmd_fenced`), e a espera adiada da rodada anterior (`sync_wait_defer`)
  nunca vale para elas: "sync waits that let later queued work run" dava 0,0
  por quadro, e 4497 esperas em 600 quadros ficaram atrás de trabalho na
  fila. Enquanto a thread de serviço espera a fence, o submit que outro
  thread do jogo pôs na fila não é reproduzido; quando a GPU passa a fence
  (no último trabalho que ela tem), fica sem nada até esse submit ser
  reproduzido e entregue (0,3 a 0,5 ms por submit, 13,8 submits por quadro).
  Agora uma espera com tempo, na vez dela, de uma sync cercada numa fila e
  cuja fence a GPU ainda não passou fica estacionada: guarda uma cópia da
  `DkFence` da sync naquele momento (a instância que a espera em ordem
  esperaria: todo o trabalho antes dela já foi entregue, e o deko3d preenche
  a fence na entrega), deixa o trabalho de depois na fila rodar e é
  respondida entre registros (`o2n_nvn_serve_early`, a cada 32 registros e
  entre chamadas) quando a cópia passa (sinalizada, com `ts_poll`) ou quando
  o tempo dela acaba ("not yet"). Com a fila vazia, a thread espera a
  campainha em fatias de 0,1 ms (`O2N_PARK_SLICE_NS`, `o2n_nvn_park_wait_ns`
  no laço de `gfx_service.c`), então um submit novo começa na hora e a
  resposta atrasa no máximo 0,1 ms depois da fence. Como a cópia é da vez da
  espera, fences da mesma sync em trabalho posterior não mudam a resposta,
  e vale também para syncs `cmd_fenced`. Não estaciona com
  `gpu_serialize`, sem tempo, sync nunca cercada ou já sinalizada, nem
  quando a resposta adiantada de `gpu_sync_ahead` vale. A chave
  `gpu_sync_park = on | off | alternate` (padrão `on`) liga, desliga ou
  alterna a cada resumo. Esperado: boa parte dos 7,6 ms de lacuna entre
  submits, e a "sync poll" do resumo cai porque a espera sai de dentro da
  chamada. A mesma rodada manda a primeira lista de um submit que começa com
  a GPU já sem nenhuma lista da fila (`ring_dry` no começo) depois de 0,1 ms
  de replay, em vez de 0,5 ms (`O2N_SPLIT_IDLE_TICKS`), e uma lista
  antecipada que vence logo depois de trabalho de compute espera até um
  draw ou uma barreira do jogo (até o dobro do prazo, ou na hora se a GPU
  estiver parada), para não pôr a espera de compute (`compute_wait`, um
  wait-for-idle) no meio de uma sequência de dispatches. A decisão fica em
  `src/common/replay_pace.c` (`o2n_split_check`, `o2n_park_wants`,
  `o2n_park_answer`, `o2n_park_slice_ns`), testada em
  `tests/test_replay_pace.py` (`tests/c/replay_pace.c`). O cache de binds
  (`gpu_bind_cache`) passa a ser `on` por padrão: a análise das chamadas
  `dkCmdBufBind*` nas filas do jogo não achou nenhuma fora de `bc_send` e
  `bind_*`, o compute não usa o cache e ele é limpo em todo submit; com `on`,
  um quadro em 8 (`O2N_BC_CONTROL_EVERY`, decidido no começo do submit,
  onde o cache é limpo) manda tudo, como controle. Linhas novas no resumo:
  "submit starts" (submits por quadro, quantos começaram com a GPU parada,
  o tempo até a primeira entrega ao driver em cada caso, listas que
  esperaram depois de compute, listas que acabaram com a espera de compute e
  as entregas ao driver por quadro, com o custo de cada), "sync waits
  parked" (estacionadas, sinalizadas, vencidas, tempo médio, chamadas e
  submits que rodaram enquanto uma estava estacionada, esperas da campainha,
  esperas que seguraram a thread na vez delas e quanto disso com trabalho na
  fila atrás, e quanto os submits da fila esperaram entre a thread vê-los e
  o replay começar) e "bind cache by frame" (chamadas de bind por draw,
  ns de bindings por draw cronometrado e GPU busy com e sem o cache).
  Ficaram de fora juntar submits (uma fence da fila no meio não deixa) e
  tirar as barreiras `Full` entre as cópias de `clear_buffer` (o dump da
  rodada 26 não tem nenhum `ClearBuffer`).
- **Docs:** sem as partes do app desktop, do AppImage, das releases e do
  WSL2, com os requisitos do macOS. Os docs herdados continuam em inglês.
- **Novos:** `README.md`, `CLAUDE.md` e este arquivo, em pt-BR;
  `pyproject.toml` (ruff), `requirements-dev.txt`, `tests/` (`unittest`) e
  `tools/shaders/build-requirements.txt`. O `.gitignore` ganhou
  `.ruff_cache/` e `tasks/`.

## O que continua como no original

- Os nomes internos: `o2n_*`, `Ounce2NX.nro`, `/switch/ounce2nx/` no
  cartão SD.
- Comentários e docstrings do código herdado não foram mexidos, com três
  exceções:
  - em `scripts/collect-licenses.py`, o docstring e o comentário da seção do
    borealis perderam o app desktop e o AppImage junto com as partes
    removidas, e o docstring ganhou o ooz;
  - o docstring do `tools/shaders/o2n_shextract.py` ganhou o item dos
    contêineres IoStore, e o item do `.pak` passou a terminar em ponto e
    vírgula;
  - com a área de stubs por módulo, o bloco do topo de
    `include/o2n/layout.h`, o comentário do `cave_start` em
    `include/o2n/gate.h` e a linha do `layout.c` em `src/runtime/README.md`
    passaram a dizer onde ficam as áreas. Os comentários de
    `o2n_layout_finish` saíram junto com a função.

  Outros ainda citam o app desktop, o AppImage ou scripts que
  saíram (por exemplo,
  `scripts/build-hacbrewpack.sh`, `scripts/build-shader-tools.sh`,
  `tools/shaders/o2n_shbuild.py`, `tools/host/o2n_shpack.py`,
  `tools/shaders/requirements.txt` e o `.gitignore`).
