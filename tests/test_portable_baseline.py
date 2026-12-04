"""EN: ROM-free checks of the baseline evidence validation.
PT-BR: Verificações sem ROM da validação das evidências da baseline.
"""
from pathlib import Path
import sys
import tempfile
import unittest

# EN: Import the collector from tools without requiring package installation.
# PT-BR: Importa o coletor de tools sem exigir instalação de pacote.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from portable_baseline import (parse_execution_summary, read_trace, read_miss_seeds,
                               summarize_capture, compare_reference, ROUTES)


def summary(mode="native", frames=3, cycles=100, native=75):
    # EN: Reproduce the pinned engine's summary schema with synthetic counters.
    # PT-BR: Reproduz o formato do resumo do motor fixado com contadores sintéticos.
    return (f"mode={mode} frames={frames} cycles={cycles} "
            f"native_cycles={native} (0.0%)\n")


def trace_line(frame):
    # EN: Synthetic trace lines contain no cartridge or game data.
    # PT-BR: As linhas de rastro sintéticas não contêm dados do cartucho ou jogo.
    return (f"{frame} trace=0000000000000000 mem=0000000000000000 "
            "PC=0000 A=00 X=00 Y=00 S=00 P=00 int=00 cycles=10 "
            "hw=0000000000000000\n").encode("ascii")


class ExecutionTests(unittest.TestCase):
    # EN: Derive percentages from integer counters, not rounded display text.
    # PT-BR: Deriva percentuais dos contadores inteiros, não do texto arredondado.
    def test_native(self):
        r = parse_execution_summary(summary(), "native", 3)
        self.assertEqual(r["native_percent"], 75.0)
        self.assertEqual(r["non_native_cycles"], 25)

    def test_zero_native_is_reported(self):
        r = parse_execution_summary(summary(native=0), "native", 3)
        self.assertEqual(r["native_cycles"], 0)

    def test_interpreter(self):
        r = parse_execution_summary(summary("interp-only", native=0), "interp-only", 3)
        self.assertEqual(r["native_percent"], 0)

    # EN: Reject contradictory or absent engine evidence.
    # PT-BR: Rejeita evidências contraditórias ou ausentes do motor.
    def test_invalid_summaries(self):
        cases = ["", summary() * 2, summary(frames=2), summary(cycles=0, native=0),
                 summary(native=101), summary("interp-only")]
        for log in cases:
            with self.subTest(log=log), self.assertRaises(RuntimeError):
                parse_execution_summary(log, "native", 3)
        with self.assertRaises(RuntimeError):
            parse_execution_summary(summary("interp-only"), "interp-only", 3)


class TraceTests(unittest.TestCase):
    # EN: Exercise line-ending normalization, missing frames and malformed evidence.
    # PT-BR: Exercita normalização de quebras de linha, frames ausentes e evidências inválidas.
    def test_trace_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trace.hash"
            good = trace_line(0) + trace_line(1)
            path.write_bytes(good.replace(b"\n", b"\r\n"))
            self.assertEqual(read_trace(path, 2), good.splitlines())
            for bad in (trace_line(0), trace_line(0) * 2,
                        trace_line(1) + trace_line(0), b"junk\njunk\n"):
                path.write_bytes(bad)
                with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                    read_trace(path, 2)


class SeedTests(unittest.TestCase):
    # EN: Accept only observed ROM addresses, ignoring RAM diagnostic comments.
    # PT-BR: Aceita apenas endereços ROM observados, ignorando comentários diagnósticos RAM.
    def test_miss_seeds(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "miss.txt"
            path.write_text("# 6000 10 1\n4k:1F:FF50 2\n4k:00:8000 3\n4k:1F:FF50 1\n")
            self.assertEqual(read_miss_seeds(path), [(0, 0x8000), (31, 0xff50)])
            for bad in ("# only RAM\n", "4k:20:8000 1\n", "4k:00:6000 1\n",
                        "4k:00:8000 0\n", "unexpected\n"):
                path.write_text(bad)
                with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                    read_miss_seeds(path)


class CaptureTests(unittest.TestCase):
    # EN: Report capture counts without exposing any captured bytes.
    # PT-BR: Relata contagens de captura sem expor bytes capturados.
    def test_capture_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "capture.txt"
            path.write_text("# sample\ninsn 6000 EA 1\ncode 6000 00000000 1 6000\ndata 00\n")
            self.assertEqual(summarize_capture(path),
                             {"instruction_variants": 1, "snapshots": 1, "volatile_records": 0})
            path.write_text("# empty\n")
            with self.assertRaises(RuntimeError):
                summarize_capture(path)


class ExtendedRouteTests(unittest.TestCase):
    # EN: The extended route must preserve all original input events.
    # PT-BR: A rota estendida deve preservar todos os eventos originais.
    def test_route_prefix(self):
        frames, original = ROUTES["baseline"]
        extended_frames, extended = ROUTES["extended"]
        self.assertEqual(frames, 3000)
        self.assertEqual(extended_frames, 12000)
        self.assertTrue(extended.startswith(original))
        events = [int(line.split()[0]) for line in extended.splitlines()]
        self.assertEqual(events, sorted(set(events)))
        self.assertLess(events[-1], extended_frames)
        self.assertEqual(events[len(original.splitlines())], frames)

    # EN: Historical comparison detects changed or missing reference frames.
    # PT-BR: A comparação histórica detecta frames alterados ou ausentes.
    def test_reference_prefix(self):
        compare_reference([b"a", b"b", b"c"], [b"a", b"b"])
        with self.assertRaisesRegex(RuntimeError, "frame 1"):
            compare_reference([b"a", b"x"], [b"a", b"b"])
        with self.assertRaisesRegex(RuntimeError, "shorter"):
            compare_reference([b"a"], [b"a", b"b"])

    # EN: Seven non-native cycles must not be rounded to exactly 100%.
    # PT-BR: Sete ciclos não nativos não devem ser arredondados para 100% exatos.
    def test_near_total_coverage(self):
        result = parse_execution_summary(
            summary(frames=3000, cycles=89339128, native=89339121), "native", 3000)
        self.assertEqual(result["non_native_cycles"], 7)
        self.assertLess(result["native_percent"], 100.0)


if __name__ == "__main__":
    unittest.main()
