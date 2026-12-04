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
import subprocess
import sys
import time

# EN: Reuse the upstream input route so both execution modes receive identical commands.
# PT-BR: Reutiliza a rota de entradas original para que ambos os modos recebam comandos idênticos.
from cycle_probe import ROUTE

ROOT = Path(__file__).resolve().parents[1]
FRAMES = 3000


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


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", required=True, type=Path)
    ap.add_argument("--rom", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()
    exe, rom, out = (p.resolve() for p in (a.exe, a.rom, a.out))
    if not exe.is_file() or not rom.is_file() or a.timeout <= 0:
        ap.error("existing executable and ROM, and positive timeout required")
    # EN: Preserve previous evidence rather than accidentally comparing stale output.
    # PT-BR: Preserva as evidências anteriores e evita comparar resultados antigos por engano.
    if out.exists():
        ap.error("output already exists; choose a new evidence directory")
    out.mkdir(parents=True)
    route = out / "route.txt"
    route.write_text(ROUTE, encoding="ascii", newline="\n")
    # EN: Record build identity, environment and inputs for reproducible comparisons.
    # PT-BR: Registra identidade do binário, ambiente e entradas para comparações reproduzíveis.
    result = {
        "commit": git("rev-parse", "HEAD"),
        "submodules": git("submodule", "status", "--recursive"),
        "tracked_changes": git("status", "--porcelain", "--untracked-files=no"),
        "platform": platform.platform(), "machine": platform.machine(),
        "python": platform.python_version(),
        "binary_sha256": sha256(exe), "rom_sha256": sha256(rom),
        "route_sha256": sha256(route), "frames": FRAMES, "alignment": 0,
        "runs": {}, "parity": False,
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
            args = [str(exe), str(rom), "--no-save", "--frames", str(FRAMES),
                    "--align", "0", "--ram-init", "pattern", "--input", str(route),
                    "--voxel", "stock", "--hash-out", str(trace), *extra]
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
                lines = trace.read_bytes().splitlines()
                run["trace_lines"] = len(lines)
                if len(lines) != FRAMES or any(not line.strip() for line in lines):
                    raise RuntimeError(f"{name}: incomplete or empty trace")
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
        print(f"PASS: {FRAMES} stock frames; native/interpreter traces identical")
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
