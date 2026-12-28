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
  (`s.MaxLevelRequestsAtOnceWhileInMatch = 1`). A ferramenta também impede
  que pacotes carreguem (`utoc` e `block` no `cvars.ini`): o leitor de
  IoStore (`tools/shaders/o2n_iostore.py`) passa a ler o índice de diretórios
  da tabela, e o tipo do chunk de dados de cada pacote bloqueado vira 0 no
  pacote de sobreposição, de modo que a busca na tabela não o acha mais. No
  Orbitals, o bloqueado é o `DA_CinematicDebug`, a lista de cinemáticas do
  menu de debug, que o GameState importa e que puxa 60 LevelSequences e
  níveis de outras regiões para toda partida (uns 270 MiB). Testes em
  `tests/test_cvarpack.py` e `tests/test_iostore.py`, com um pak e uma
  tabela montados no próprio teste.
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
