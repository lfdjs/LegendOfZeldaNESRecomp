#!/usr/bin/env python3
"""EN: Linux stock-ROM baseline: compare native and interpreter observable traces.
PT-BR: Referência da ROM original no Linux: compara os rastros observáveis
        da execução recompilada com os do interpretador.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

# EN: Reuse the upstream input route so both execution modes receive identical commands.
# PT-BR: Reutiliza a rota de entradas original para que ambos os modos recebam comandos idênticos.
from cycle_probe import ROUTE

ROOT = Path(__file__).resolve().parents[1]
FRAMES = 3000

# EN: Preserve the original 3000-frame prefix and exercise additional input
# combinations afterward. This is a deterministic stress route, not a claim
# that particular rooms or dungeons are reached.
# PT-BR: Preserva o prefixo original de 3000 frames e exercita combinações
# adicionais de comandos. É uma rota determinística de stress, não uma
# afirmação de que certas salas ou dungeons são alcançadas.
EXTENDED_ROUTE = ROUTE + (
    "3000 LEFT A\n3240 -\n3300 DOWN A\n3540 -\n3600 RIGHT A\n"
    "3840 -\n3900 UP A\n4140 -\n4200 START\n4208 -\n"
    "4320 RIGHT\n4330 -\n4380 LEFT\n4390 -\n4500 START\n4508 -\n"
    "4620 UP B\n4920 -\n5000 LEFT A\n5300 -\n5400 DOWN B\n"
    "5700 -\n5800 RIGHT A\n6100 -\n6200 UP A\n6500 -\n"
    "6600 LEFT B\n6900 -\n7000 DOWN A\n7300 -\n7400 RIGHT B\n"
    "7700 -\n7800 UP A\n8100 -\n8200 START\n8208 -\n"
    "8400 START\n8408 -\n8500 LEFT A\n8800 -\n8900 DOWN A\n"
    "9200 -\n9300 RIGHT A\n9600 -\n9700 UP A\n10000 -\n"
    "10100 LEFT B\n10400 -\n10500 DOWN B\n10800 -\n"
    "10900 RIGHT A\n11200 -\n11300 UP A\n11600 -\n"
)
ROUTES = {"baseline": (FRAMES, ROUTE), "extended": (12000, EXTENDED_ROUTE)}

# EN: Match the pinned cycle host's terminal summary, not incidental diagnostic lines.
# PT-BR: Reconhece o resumo final do host fixado, não linhas incidentais de diagnóstico.
SUMMARY = re.compile(
    r"^mode=(native|interp-only) frames=(\d+) cycles=(\d+) "
    r"native_cycles=(\d+) \([0-9]+\.[0-9]+%\)$", re.MULTILINE
)
TRACE_LINE = re.compile(
    rb"^(\d+) trace=[0-9A-F]{16} mem=[0-9A-F]{16} PC=[0-9A-F]{4} "
    rb"A=[0-9A-F]{2} X=[0-9A-F]{2} Y=[0-9A-F]{2} S=[0-9A-F]{2} "
    rb"P=[0-9A-F]{2} int=[01]{2} cycles=\d+ hw=[0-9A-F]{16}$"
)


# EN: Check actual native work; an identical all-interpreter pair is not a native baseline.
# PT-BR: Verifica trabalho nativo efetivo; duas execuções interpretadas não validam a recompilação.
def parse_execution_summary(log_text, expected_mode, frames):
    matches = SUMMARY.findall(log_text)
    if len(matches) != 1:
        raise RuntimeError("missing or ambiguous engine execution summary")
    mode, count, cycles, native = matches[0]
    count, cycles, native = int(count), int(cycles), int(native)
    if mode != expected_mode or count != frames or cycles <= 0 or not 0 <= native <= cycles:
        raise RuntimeError("unexpected engine mode, frame count or cycle counters")
    if mode == "interp-only" and native:
        raise RuntimeError("interpreter-only run reported native cycles")
    return {
        "mode": mode, "frames": count, "cycles": cycles,
        "native_cycles": native,
        # EN: Keep enough precision to distinguish near-total coverage from 100%.
        # PT-BR: Mantém precisão para distinguir cobertura quase total de 100%.
        "native_percent": round(100 * native / cycles, 8),
        "non_native_cycles": cycles - native,
    }


# EN: Require a complete ordered trace, rather than accepting arbitrary nonempty lines.
# PT-BR: Exige um rastro completo e ordenado, em vez de aceitar linhas não vazias quaisquer.
def read_trace(path, frames):
    lines = path.read_bytes().splitlines()
    if len(lines) != frames:
        raise RuntimeError("incomplete trace")
    for index, line in enumerate(lines):
        match = TRACE_LINE.fullmatch(line)
        if not match or int(match.group(1)) != index:
            raise RuntimeError(f"invalid or out-of-order trace at frame {index}")
    return lines


# EN: Compare an immutable reference prefix; report the exact divergent frame.
# PT-BR: Compara prefixo de referência imutável; informa o frame divergente exato.
def compare_reference(lines, reference):
    if len(lines) < len(reference):
        raise RuntimeError("execution shorter than reference")
    for index, (actual, expected) in enumerate(zip(lines, reference)):
        if actual != expected:
            raise RuntimeError(f"reference mismatch at frame {index}")


# EN: Hash files incrementally to identify inputs without copying their contents into logs.
# PT-BR: Calcula hashes de forma incremental para identificar entradas sem copiar seu conteúdo para os logs.
def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


# EN: Git metadata is diagnostic; missing Git must not prevent the runtime comparison.
# PT-BR: Os metadados Git são diagnósticos; a ausência do Git não deve impedir a comparação de execução.
def git(*args):
    try:
        p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                           text=True, timeout=30, check=True)
        return p.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


# EN: Keep only bank/address instruction starts; never copy ROM bytes or RAM snapshots.
# PT-BR: Mantém apenas banco/endereço de início de instrução; não copia bytes ROM nem snapshots RAM.
def read_miss_seeds(path):
    seeds = set()
    for line in path.read_text(encoding="ascii").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        match = re.fullmatch(r"4k:([0-9A-Fa-f]{2}):([0-9A-Fa-f]{4}) ([0-9]+)", line)
        if not match:
            raise RuntimeError("unexpected miss-log record")
        bank, addr = int(match[1], 16), int(match[2], 16)
        if bank >= 32 or not 0x8000 <= addr <= 0xffff or int(match[3]) <= 0:
            raise RuntimeError("invalid MMC1 instruction start")
        seeds.add((bank, addr))
    if not seeds:
        raise RuntimeError("empty ROM seed discovery")
    return sorted(seeds)


# EN: Record counts only in the shareable summary; capture bytes remain local.
# PT-BR: Registra apenas contagens no resumo compartilhável; bytes ficam locais.
def summarize_capture(path):
    counts = {"instruction_variants": 0, "snapshots": 0, "volatile_records": 0}
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith("insn "):
            counts["instruction_variants"] += 1
        elif line.startswith("code "):
            counts["snapshots"] += 1
        elif line.startswith("volatile "):
            counts["volatile_records"] += 1
    if not counts["instruction_variants"] or not counts["snapshots"]:
        raise RuntimeError("no usable RAM capture evidence")
    return counts


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", required=True, type=Path)
    ap.add_argument("--rom", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--timeout", type=int, default=600)
    # EN: Default stays byte-for-byte compatible with the original reference route.
    # PT-BR: O padrão continua compatível byte a byte com a rota de referência original.
    ap.add_argument("--route", choices=ROUTES, default="baseline")
    ap.add_argument("--reference-trace", type=Path,
                    help="original 3000-frame trace to verify as a prefix")
    ap.add_argument("--collect-seeds", action="store_true",
                    help="collect ROM instruction starts in interpreter run (timings not comparable)")
    ap.add_argument("--collect-ram", action="store_true",
                    help="collect local RAM views during interpreter run (do not share capture)")
    a = ap.parse_args()
    exe, rom, out = (p.resolve() for p in (a.exe, a.rom, a.out))
    if not exe.is_file() or not rom.is_file() or a.timeout <= 0:
        ap.error("existing executable and ROM, and positive timeout required")
    # EN: Preserve previous evidence rather than accidentally comparing stale output.
    # PT-BR: Preserva as evidências anteriores e evita comparar resultados antigos por engano.
    # EN: RAM snapshots can contain game bytes and data; keep them in ignored local/.
    # PT-BR: Snapshots RAM podem conter bytes do jogo e dados; mantenha em local/ ignorado.
    if a.collect_ram and not out.is_relative_to((ROOT / "local").resolve()):
        ap.error("--collect-ram requires an output directory under repository local/")
    if out.exists():
        ap.error("output already exists; choose a new evidence directory")
    # EN: Load the reference before starting either subprocess; never overwrite it.
    # PT-BR: Carrega a referência antes dos subprocessos; nunca a sobrescreve.
    frames, route_text = ROUTES[a.route]
    reference = None
    if a.reference_trace:
        try:
            reference = read_trace(a.reference_trace.resolve(), FRAMES)
        except (OSError, RuntimeError) as exc:
            ap.error(f"invalid reference trace: {exc}")
    out.mkdir(parents=True)
    route = out / "route.txt"
    route.write_text(route_text, encoding="ascii", newline="\n")
    # EN: Record build identity, environment and inputs for reproducible comparisons.
    # PT-BR: Registra identidade do binário, ambiente e entradas para comparações reproduzíveis.
    result = {
        "commit": git("rev-parse", "HEAD"),
        "submodules": git("submodule", "status", "--recursive"),
        "tracked_changes": git("status", "--porcelain", "--untracked-files=no"),
        "platform": platform.platform(), "machine": platform.machine(),
        "python": platform.python_version(),
        "binary_sha256": sha256(exe), "rom_sha256": sha256(rom),
        "route_sha256": sha256(route), "route": a.route, "frames": frames, "alignment": 0,
        "reference_prefix_match": None,
        "reference_trace_sha256": (hashlib.sha256(b"\n".join(reference) + b"\n").hexdigest()
                                   if reference is not None else None),
        "runs": {}, "parity": False, "collect_seeds": a.collect_seeds, "collect_ram": a.collect_ram,
    }
    # EN: Use dummy SDL drivers and bypass the launcher for headless stock testing.
    # PT-BR: Usa drivers SDL fictícios e ignora o launcher no teste do modo original sem janela.
    env = dict(os.environ, NESRECOMP_NO_LAUNCHER="1",
               SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy")
    traces = {}
    try:
        # EN: The only execution-mode difference is --interp-only; saves are disabled in both runs.
        # PT-BR: A única diferença no modo de execução é --interp-only; saves ficam desativados em ambos.
        for name, extra in (("native", []), ("interp", ["--interp-only"])):
            trace = out / (name + ".hash")
            log = out / (name + ".log")
            args = [str(exe), str(rom), "--no-save", "--frames", str(frames),
                    "--align", "0", "--ram-init", "pattern", "--input", str(route),
                    "--hash-out", str(trace), *extra]
            # EN: Stock uses the engine's default picture; no title-specific --voxel option
            # is available in the standalone stock target, and headless loads no mods-root.
            # PT-BR: Stock usa a imagem padrão do motor; o alvo independente não oferece
            # --voxel, e a execução sem janela não carrega um mods-root.
            # EN: Instrument only the interpreter to discover all observed ROM starts.
            # PT-BR: Instrumenta apenas o interpretador para descobrir todos os inícios ROM observados.
            if a.collect_seeds and name == "interp":
                args += ["--miss-log", str(out / "rom-misses.txt")]
            # EN: Capture the interpreted RAM instructions without changing the route.
            # PT-BR: Captura instruções RAM interpretadas sem alterar a rota.
            if a.collect_ram and name == "interp":
                args += ["--capture-log", str(out / "ram-raw.txt")]
            start = time.monotonic()
            run = result["runs"][name] = {"status": "started", "log": log.name}
            try:
                # EN: Capture both output streams and bound the runtime of each subprocess.
                # PT-BR: Captura as duas saídas e limita o tempo de execução de cada subprocesso.
                with log.open("wb") as stream:
                    p = subprocess.run(args, cwd=out, env=env, stdout=stream,
                                       stderr=subprocess.STDOUT, timeout=a.timeout)
                run["exit_code"] = p.returncode
                if p.returncode:
                    raise RuntimeError(f"{name}: exit {p.returncode}; see {log}")
                # EN: Normalize line endings and reject incomplete traces before testing equality.
                # PT-BR: Normaliza quebras de linha e rejeita rastros incompletos antes de comparar igualdade.
                lines = read_trace(trace, frames)
                run["trace_lines"] = len(lines)
                # EN: Validate the engine counters independently of trace parity.
                # PT-BR: Valida os contadores do motor independentemente da igualdade dos rastros.
                run["execution"] = parse_execution_summary(
                    log.read_text(encoding="utf-8", errors="replace"),
                    "native" if name == "native" else "interp-only", frames
                )
                traces[name] = lines
                run["trace_sha256"] = hashlib.sha256(
                    b"\n".join(lines) + b"\n").hexdigest()
                run["status"] = "ok"
            except Exception:
                run["status"] = "failed"
                raise
            # EN: Keep elapsed time even if the subprocess or trace validation fails.
            # PT-BR: Mantém o tempo decorrido mesmo se o subprocesso ou a validação falhar.
            finally:
                run["seconds"] = round(time.monotonic() - start, 3)
        # EN: Compare every frame, recording the first divergent index on failure.
        # PT-BR: Compara cada frame e registra o índice da primeira divergência em caso de falha.
        result["parity"] = traces["native"] == traces["interp"]
        if not result["parity"]:
            result["first_difference_index"] = next(
                i for i, (left, right) in enumerate(zip(traces["native"], traces["interp"]))
                if left != right)
            raise RuntimeError("native/interpreter mismatch")
        # EN: Require historical prefix parity independently of the current pair.
        # PT-BR: Exige paridade do prefixo histórico independentemente do par atual.
        if reference is not None:
            result["reference_prefix_match"] = False
            compare_reference(traces["native"], reference)
            result["reference_prefix_match"] = True
        # EN: Preserve the parity result even when native execution was not exercised.
        # PT-BR: Preserva o resultado da igualdade mesmo quando não houve execução nativa.
        native = result["runs"]["native"]["execution"]
        result["native_exercised"] = native["native_cycles"] > 0
        if not result["native_exercised"]:
            raise RuntimeError("traces match, but no recompiled cycles were executed")
        # EN: Publish reusable seeds only after successful differential validation.
        # PT-BR: Publica seeds reutilizáveis somente após validação diferencial bem-sucedida.
        if a.collect_seeds or a.collect_ram:
            data = rom.read_bytes()
            if len(data) != 131088 or data[:4] != b"NES\x1a":
                raise RuntimeError("seed discovery requires a 128 KiB iNES payload")
            payload_sha = hashlib.sha256(data[16:]).hexdigest()
        if a.collect_seeds:
            seeds = read_miss_seeds(out / "rom-misses.txt")
            seed_file = out / "seeds.txt"
            seed_file.write_text(
                "# payload-sha256=" + payload_sha + "\n" +
                "# EN: Observed ROM instruction starts, 4 KiB banks.\n" +
                "# PT-BR: Inicios de instrucoes ROM observados, bancos de 4 KiB.\n" +
                "".join(f"4k:{bank:02X}:{addr:04X}\n" for bank, addr in seeds),
                encoding="ascii", newline="\n")
            result["discovery"] = {"payload_sha256": payload_sha,
                                   "seed_count": len(seeds),
                                   "seed_sha256": sha256(seed_file)}
        # EN: Promote the raw local capture only after trace parity; bind it to the ROM.
        # PT-BR: Promove a captura bruta local só após paridade; vincula à ROM.
        if a.collect_ram:
            raw = out / "ram-raw.txt"
            stats = summarize_capture(raw)
            capture = out / "ram-capture.txt"
            capture.write_bytes(("# payload-sha256=" + payload_sha + "\n").encode("ascii")
                                + raw.read_bytes())
            result["ram_discovery"] = dict(stats, payload_sha256=payload_sha,
                                           capture_sha256=sha256(capture),
                                           capture_bytes=capture.stat().st_size)
        print(f"PASS: {frames} stock frames; traces identical; "
              f"native cycles {native['native_percent']:.8f}%; "
              f"non-native cycles {native['non_native_cycles']}")
        return 0
    except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
        result["error"] = str(exc)
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    # EN: Persist the summary even on failure so the next debugging step has evidence.
    # PT-BR: Persiste o resumo mesmo em caso de falha para fundamentar a próxima etapa de diagnóstico.
    finally:
        (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n",
                                          encoding="utf-8")
        print(f"Evidence: {out / 'summary.json'}")


if __name__ == "__main__":
    sys.exit(main())
