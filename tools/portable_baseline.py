#!/usr/bin/env python3
"""Linux stock-ROM baseline: compare native and interpreter observable traces."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from cycle_probe import ROUTE

ROOT = Path(__file__).resolve().parents[1]
FRAMES = 3000


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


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
    if out.exists():
        ap.error("output already exists; choose a new evidence directory")
    out.mkdir(parents=True)
    route = out / "route.txt"
    route.write_text(ROUTE, encoding="ascii", newline="\n")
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
    env = dict(os.environ, NESRECOMP_NO_LAUNCHER="1",
               SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy")
    traces = {}
    try:
        for name, extra in (("native", []), ("interp", ["--interp-only"])):
            trace = out / (name + ".hash")
            log = out / (name + ".log")
            args = [str(exe), str(rom), "--no-save", "--frames", str(FRAMES),
                    "--align", "0", "--ram-init", "pattern", "--input", str(route),
                    "--voxel", "stock", "--hash-out", str(trace), *extra]
            start = time.monotonic()
            run = result["runs"][name] = {"status": "started", "log": log.name}
            try:
                with log.open("wb") as stream:
                    p = subprocess.run(args, cwd=out, env=env, stdout=stream,
                                       stderr=subprocess.STDOUT, timeout=a.timeout)
                run["exit_code"] = p.returncode
                if p.returncode:
                    raise RuntimeError(f"{name}: exit {p.returncode}; see {log}")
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
            finally:
                run["seconds"] = round(time.monotonic() - start, 3)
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
    finally:
        (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n",
                                          encoding="utf-8")
        print(f"Evidence: {out / 'summary.json'}")


if __name__ == "__main__":
    sys.exit(main())
