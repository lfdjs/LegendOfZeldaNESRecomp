# Portable — Linux stock first

Starting title revision: 525c769eff1a8ec6b93ace65acbd0505c3097819.
Keep master and the pinned NESRecomp/recomp-ui submodules unchanged.

## Bilingual source comments / Comentários bilíngues no código

EN: Every new or modified logical block on portable must have explanatory
comments in English and Brazilian Portuguese (EN / PT-BR), using the native
comment syntax of the file. Explain intent, relevant constraints, invariants,
platform assumptions and reasons for non-obvious implementation choices.
Keep both versions synchronized when changing behavior. Avoid redundant
line-by-line restatements. Do not translate identifiers or protocol keys.
Existing untouched upstream code and generated code need not be rewritten.
Apply the same convention to tests, build scripts and future engine changes.

PT-BR: Cada bloco lógico novo ou alterado na branch portable deve conter
comentários explicativos em inglês e português brasileiro (EN / PT-BR),
usando a sintaxe de comentário própria do arquivo. Explique a finalidade,
restrições relevantes, invariantes, premissas de plataforma e motivos das
decisões de implementação não evidentes. Mantenha as duas versões
sincronizadas quando o comportamento mudar. Evite repetir literalmente cada
linha. Não traduza identificadores nem chaves de protocolo. Não é necessário
reescrever código upstream intacto nem arquivos gerados. Aplique a mesma
convenção aos testes, scripts de build e futuras alterações no motor.

## Scope

Phase 1: original USA PRG0/PRG1 cartridge, native Linux desktop executable,
stock 256x240 picture, original audio and controls, battery saves and state
continuation. Compare native and interpreter execution and validate the actual
SDL renderer. No Wine/Proton. No HD, voxel, first-person or seamless world
work in this phase. The Linux wrapper defaults to a separate stock-only
build; existing enhanced sources and direct CMake defaults remain intact.

Phase 2 (after stock acceptance): enhancements, memory and GPU measurements.
Other operating systems and consoles are deferred until Linux validation.

## Architecture boundaries

The title invokes the engine's 6502-to-C generator during configuration.
The engine owns CPU, interpreter, PPU/APU, mapper, timing, state and SDL host.
The title uses CycHostExtras for game-specific presentation and events.
Recomp-ui owns launcher and menu integration. Prefer existing interfaces.
Cross-builds require a separate host recompiler, but are out of scope here.

## Stock-only discovery / Descoberta exclusivamente Stock

EN: The USA Rev A payload (CRC32 eaf7ed72) failed upstream discovery because
five enhancement hook signatures did not match. The stock-only target uses a
separate game config, the engine's default host, no HD_PACKS, no title mods,
and no imported revision-specific seeds, captures or SRAM maps. The initial
native coverage may be lower; collect evidence before adding discovery data.
The compiler's own validation and runtime image checks remain enabled.
Only the locally compiled image is accepted; no new global allowlist entry.
SDL2 is required for the Linux desktop target. Install the distribution's
SDL2 development package (Arch: sdl2-compat; Debian/Ubuntu: libsdl2-dev;
Fedora: use the provider of cmake(SDL2)). CMake requires SDL2Config.cmake
and SDL2::SDL2. The preflight checks these before code generation.

PT-BR: Instale o pacote SDL2 de desenvolvimento da distribuição. O preflight
verifica SDL2Config.cmake e SDL2::SDL2 antes da geração de código.

PT-BR: O payload USA Rev A (CRC32 eaf7ed72) falhou na descoberta upstream
porque cinco assinaturas de hooks de aprimoramentos não corresponderam.
O alvo Stock usa configuração separada, host padrão do motor, sem HD_PACKS,
mods do jogo, seeds, capturas ou mapas SRAM específicos de outra revisão.
A cobertura nativa inicial pode ser menor; colete evidências antes de incluir
dados de descoberta. As validações do recompilador e do cartucho são mantidas.
Somente a imagem compilada localmente é aceita; não há nova entrada na lista
global. SDL2 é obrigatório para o alvo desktop Linux.

Use a fresh build directory for stock-only to avoid old staged mod packages.
Direct CMake selects this mode with -DZELDA_PORTABLE_STOCK_ONLY=ON.
The Linux wrapper uses it by default; set ZELDA_PORTABLE_STOCK_ONLY=OFF only
for future enhanced builds (use a separate build directory).

## Linux reference run

Use your own USA PRG0 or USA Rev A (PRG1) ROM, Python 3.11+, CMake, C/C++ and SDL2 development
dependencies. From the repository root in Bash:

```sh
set -o pipefail
mkdir -p local/portable/01
git submodule update --init --recursive 2>&1 | tee local/portable/01/submodules.log
ROM="/absolute/path/to/Legend of Zelda.nes"
bash tools/build-linux.sh --rom "$ROM" --config prod --no-package \
  --build-dir "$PWD/build-portable-linux" --jobs 4 \
  2>&1 | tee local/portable/01/build.log
```

Stop on build failure and share the log. Locate the executable with
`find build-portable-linux -type f -name LegendOfZeldaNESRecomp`.
Set EXE to the returned path and run:

```sh
python3 tools/portable_baseline.py --exe "$EXE" --rom "$ROM" \
  --out local/portable/01/baseline
```

Use a fresh output directory on reruns. The baseline reuses the upstream
3000-frame route, runs headless without battery saving, with no mods-root,
and checks the pinned engine's trace format, sequential frame indices and exact
line equality. It also validates the final mode, frame and cycle counters,
records native coverage in summary.json and rejects an all-interpreter pair.
Non-native cycles are a remainder, not necessarily interpreted CPU instructions.
No minimum coverage beyond nonzero is asserted yet.

EN: Run the collector's ROM-free regression tests before the baseline.
PT-BR: Execute os testes de regressão do coletor, sem ROM, antes da baseline.

```sh
python3 -m unittest discover -s tests -p 'test_portable_baseline.py' -v
```
No actual Linux window, audio device or controller is tested by this script.

Then test the desktop binary in stock mode with --no-save. Confirm the
launcher selection has no enhancements enabled. Test title screen, file
selection, overworld, cave, movement, audio and exit. Log the effective SDL
renderer (including any fallback). Test battery persistence separately with
a disposable copy of progress, not an existing player save.

The standalone canvas test is available via cmake -S tests -B
build-portable-unit; it requires no ROM or SDL and is optional for stock.

Share build.log, baseline/summary.json, native.log and interp.log.
Review private paths before sharing. Never commit cartridge images, generated
game code, captures or saves; local/ is already ignored.

## Local ROM discovery / Descoberta ROM local

EN: After the initial baseline passes, collect ROM starts from the interpreter
on the same 3000-frame route. The collector checks trace parity before writing
seeds.txt, containing only bank/address pairs and a payload identity. CMake
rejects seed files from other images. No RAM snapshots or ROM bytes are stored
in this seed file. Use a separate build directory for the experimental build.
The instrumented interpreter timing is not a performance benchmark.

PT-BR: Após aprovação da baseline inicial, colete pontos de entrada ROM do
interpretador na mesma rota de 3000 frames. O coletor verifica a igualdade dos
rastros antes de gravar seeds.txt, contendo apenas banco/endereço e identidade
do payload. O CMake rejeita seeds de outras imagens. O arquivo não contém
snapshots RAM nem bytes ROM. Use um diretório de build separado. O tempo do
interpretador instrumentado não é um benchmark de desempenho.

```sh
python3 tools/portable_baseline.py --exe "$EXE" --rom "$ROM" \
  --out local/portable/01-e1/discovery --collect-seeds
ZELDA_PORTABLE_SEED_FILE="$PWD/local/portable/01-e1/discovery/seeds.txt" \
  bash tools/build-linux.sh --rom "$ROM" --config prod --no-package \
  --build-dir "$PWD/build-portable-stock-seeds" --jobs 4
python3 tools/portable_baseline.py \
  --exe "$PWD/build-portable-stock-seeds/LegendOfZeldaNESRecomp" \
  --rom "$ROM" --out local/portable/01-e1/validation
```

EN: Accept the experimental build only if its trace also matches the original
baseline, and record the change in native coverage. Keep local evidence ignored.
PT-BR: Aceite o build experimental somente se o rastro também coincidir com a
baseline original e registre a mudança de cobertura nativa. Mantenha as
evidências locais ignoradas pelo Git.

## Local RAM discovery / Descoberta RAM local

EN: With the ROM-seeded build, capture interpreted RAM code using
--collect-ram, then supply ZELDA_PORTABLE_CAPTURE_FILE alongside the original
seed file in a new build directory. The capture can contain ROM-derived bytes
and RAM data. Keep both raw and promoted captures under ignored local/;
do not share them, generated C, or replay segments. Share only summary.json
and codegen/runtime logs. The capture is bound to the cartridge payload,
and runtime view validation remains enabled. The collector checks trace parity
before promotion, but actual correctness still requires the post-build baseline.

PT-BR: Com o build de seeds ROM, capture código RAM interpretado usando
--collect-ram e informe ZELDA_PORTABLE_CAPTURE_FILE junto às seeds originais
em outro diretório de build. A captura pode conter bytes derivados da ROM
e dados RAM. Mantenha capturas brutas e promovidas em local/ ignorado;
não compartilhe capturas, C gerado nem segmentos de replay. Compartilhe apenas
summary.json e logs de codegen/execução. A captura é vinculada ao payload,
e a validação de views em execução permanece ativa. O coletor verifica a
paridade antes de promover a captura, mas o novo build exige nova baseline.

```sh
python3 tools/portable_baseline.py \
  --exe "$PWD/build-portable-stock-seeds/LegendOfZeldaNESRecomp" \
  --rom "$ROM" --out local/portable/01-e2/discovery --collect-ram
ZELDA_PORTABLE_SEED_FILE="$PWD/local/portable/01-e1/discovery/seeds.txt" \
ZELDA_PORTABLE_CAPTURE_FILE="$PWD/local/portable/01-e2/discovery/ram-capture.txt" \
  bash tools/build-linux.sh --rom "$ROM" --config prod --no-package \
  --build-dir "$PWD/build-portable-stock-ram" --jobs 4
python3 tools/portable_baseline.py \
  --exe "$PWD/build-portable-stock-ram/LegendOfZeldaNESRecomp" \
  --rom "$ROM" --out local/portable/01-e2/validation
```

## Extended deterministic validation / Validação determinística estendida

EN: After validating ROM and RAM discovery on the original route, test the
same executable on 12000 frames, preserving the first 3000 events by frame
and adding new directional, attack and menu inputs. This is a stress route,
not a verified walkthrough; scene coverage still requires visual evidence.
The historical reference is checked before any new discovery is promoted.
Native percentage now uses eight decimal places; integer cycle counters
remain authoritative.

PT-BR: Após validar a descoberta ROM e RAM na rota original, teste o mesmo
executável em 12000 frames, preservando os eventos dos primeiros 3000 frames
e acrescentando direções, ataques e comandos de menu. É uma rota de stress,
não um percurso de jogo verificado; cobertura de cenários ainda exige
evidência visual. A referência histórica é conferida antes de promover
qualquer nova descoberta. O percentual nativo usa oito casas decimais;
os contadores inteiros de ciclos continuam sendo a referência.

```sh
python3 tools/portable_baseline.py \
  --exe "$PWD/build-portable-stock-ram/LegendOfZeldaNESRecomp" \
  --rom "$ROM" --route extended \
  --reference-trace local/portable/01-d1/baseline/native.hash \
  --out local/portable/01-e3/extended
```

EN: Do not rebuild until the unmodified V2 executable has been measured.
PT-BR: Não recompile até medir o executável V2 sem alterações.
