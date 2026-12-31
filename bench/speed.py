"""Times indexing and queries, and measures memory and index size, on a temporary copy of a repository.

python3 -B bench/speed.py <tourniquet> <repository> [--json]
"""
import json
import math
import os
from pathlib import Path
import random
import shutil
import sqlite3
import subprocess as sp
import sys
import tempfile
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import mcp_check

RUNS = 5
SYMBOLS = 20
SUFFIXES = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".mts", ".cts", ".tsx"}


def peak(process):
    """Peak memory in MB of a process that ended, or of the largest child so far outside Windows."""
    if os.name != "nt":
        import resource
        used = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        return used / (1024 * 1024 if sys.platform == "darwin" else 1024)
    import ctypes
    from ctypes import wintypes
    sizes = ["PeakWorkingSetSize", "WorkingSetSize", "a", "b", "c", "d", "PagefileUsage", "PeakPagefileUsage"]

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in sizes]
    counters = Counters(cb=ctypes.sizeof(Counters))
    read = ctypes.windll.kernel32.K32GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    assert read(int(process._handle), ctypes.byref(counters), counters.cb), ctypes.WinError()
    return counters.PeakWorkingSetSize / 2**20


def run(root, *args):
    start = perf_counter()
    process = sp.Popen([mcp_check.EXE, *args], cwd=root, stdout=sp.PIPE, stderr=sp.PIPE)
    out, err = process.communicate()
    elapsed = (perf_counter() - start) * 1000
    assert process.returncode in (0, 1), err
    return elapsed, peak(process), out


def percentiles(values):
    values = sorted(values)
    return [round(values[math.ceil(len(values) * p / 100) - 1], 1) for p in (50, 95)]


def edit(path, number):
    if path.suffix == ".go":
        path.write_bytes(path.read_bytes() + f"\nfunc benchEdit{number}() int {{ return {number} }}\n".encode())
        return
    path.write_bytes(f"function benchEdit{number}() {{ return {number} }}\n".encode() + path.read_bytes())


def main():
    exe, source = (Path(a).resolve() for a in sys.argv[1:3])
    mcp_check.EXE = exe
    random.seed(1)
    out = {"repository": source.name}
    with tempfile.TemporaryDirectory(prefix="tourniquet-bench-", ignore_cleanup_errors=True) as folder:
        root = Path(folder) / source.name
        shutil.copytree(source, root, symlinks=True, ignore=shutil.ignore_patterns(".git", ".tourniquet"))
        full, memory = [], []
        for _ in range(RUNS):
            shutil.rmtree(root / ".tourniquet", ignore_errors=True)
            elapsed, used, _ = run(root, "index")
            full.append(elapsed)
            memory.append(used)
        db = sqlite3.connect(root / ".tourniquet/index.db")
        paths = [root / p for (p,) in db.execute("SELECT path FROM files ORDER BY path")]
        called = [t for (t,) in db.execute("SELECT DISTINCT target FROM relations WHERE kind='call' AND status='resolved' ORDER BY target")]
        db.close()
        size = sum(p.stat().st_size for p in paths)
        lines = sum(p.read_bytes().count(b"\n") for p in paths)
        out |= dict(files=len(paths), lines=lines, source_mb=round(size / 1e6, 1), index_mb=round((root / ".tourniquet/index.db").stat().st_size / 1e6, 1),
                    index_ms=percentiles(full)[0], index_peak_mb=round(max(memory)))
        # A shebang has to stay on the first line.
        editable = [p for p in paths if not p.read_bytes().startswith((b"#!", b"\xef\xbb\xbf"))]
        out["no_change_ms"] = percentiles([run(root, "index")[0] for _ in range(RUNS)])[0]
        updates = []
        for number in range(RUNS):
            edit(random.choice(editable), number)
            updates.append(run(root, "index")[0])
        out["one_edit_ms"] = percentiles(updates)[0]

        symbols = random.sample(called, min(SYMBOLS, len(called)))
        queries = {"callers": lambda s: ["callers", s], "impact": lambda s: ["impact", s, "--depth", "3"]}
        for name, args in queries.items():
            out[f"cli_{name}_ms"] = percentiles([run(root, *args(s))[0] for s in symbols for _ in range(2)])
        with mcp_check.Session(root) as session:
            session.timer.cancel()
            session.start()
            session.call("index")
            timed = {}

            def ask(key, tool, **args):
                start = perf_counter()
                reply = session.call(tool, **args)
                timed.setdefault(key, []).append((perf_counter() - start) * 1000)
                assert reply["outdated_files"] == 0, reply
                return reply
            for _ in range(RUNS):
                for s in symbols:
                    ask("mcp_callers_ms", "callers", target=s)
                    ask("mcp_impact_ms", "impact", target=s, depth=3)
            for number in range(100, 140):
                edit(random.choice(editable), number)
                if number % 2:
                    assert ask("mcp_symbol_after_edit_ms", "symbol", name=f"benchEdit{number}")["total"] == 1
                else:
                    ask("mcp_callers_after_edit_ms", "callers", target=random.choice(symbols))
            out |= {k: percentiles(v) for k, v in timed.items()}
            answers = [session.call("callers", target=s) for s in symbols]
            process = session.process
        out["mcp_peak_mb"] = round(peak(process))
        # What was updated edit by edit must be what a new index says.
        shutil.rmtree(root / ".tourniquet")
        run(root, "index")
        for symbol, answer in zip(symbols, answers):
            rebuilt = mcp_check.cli(root, "callers", symbol)
            answer.pop("revision"), rebuilt.pop("revision")
            assert answer == rebuilt, symbol
    if "--json" in sys.argv:
        print(json.dumps(out))
    else:
        for key, value in out.items():
            print(f"{key:28} {' / '.join(map(str, value)) if isinstance(value, list) else value}")


if __name__ == "__main__":
    main()
