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
  memória do runtime. Amostras float ou de 16 bits, com ganho; 5.1 e 7.1 são
  mixados para estéreo (`src/runtime/s2audio.c`, tabela em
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
- **Runtime, memória dos pools:** o censo de texturas e buffers por pool só
  aparecia no log de jogos com memória preguiçosa. Agora a lista das maiores
  texturas vem com o total de todos os pools (texturas e buffers vivos,
  feitos e liberados) e com o tamanho dos pools NVN vivos por tipo
  (`census_all_log` em `src/runtime/nvn_dk.c`).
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
