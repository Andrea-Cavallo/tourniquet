"""Measure serial stdio queries immediately after edits and between them."""
from collections import defaultdict
import math
import shutil
import sys
from pathlib import Path
import tempfile
from time import perf_counter_ns

from mcp_check import Session, cli


def measure(root, clean, count=100):
    samples = defaultdict(list)
    if len(sys.argv) > 1:
        source = Path(sys.argv[1]).resolve()
        if root.resolve().is_relative_to(source):
            raise ValueError("Source must not contain the temporary directory")
        shutil.copytree(source, root, dirs_exist_ok=True, symlinks=True,
                        ignore=shutil.ignore_patterns(".git", ".tourniquet"))
    else:
        for i in range(400):
            (root / f"f{i}.js").write_text(f"export function fn{i}(x) {{ return x + {i} }}\n")
    with Session(root, profile=True) as session:
        session.start()
        files = sorted(p for p in root.rglob("*.js") if not p.is_symlink() and not p.read_bytes().startswith(b"#!"))
        print(session.call("index")["files"], "files")
        for i in range(count * 2):
            path = files[(i * 73) % len(files)]
            name = f"edited{i}"
            contents = path.read_bytes()
            path.write_bytes(f"function {name}(x) {{ return x * {i} }}\n".encode() + contents)
            for j in range(4):
                tool = ["symbol", "search"][(i + j) % 2]
                args = {"name": name} if tool == "symbol" else {"query": name}
                start = perf_counter_ns()
                reply = session.call(tool, **args)
                elapsed = perf_counter_ns() - start
                line = session.process.stderr.readline().split()
                assert line[:2] == [b"tourniquet", b"profile"], line
                assert reply["outdated_files"] == 0 and reply["symbols"], (path, name, reply)
                assert reply["symbols"][0]["id"] == f"{path.relative_to(root).as_posix()}#{name}", reply
                samples[tool, "edit" if j == 0 else "warm"].append((elapsed, int(line[2]), int(line[3])))
        shutil.copytree(root, clean, dirs_exist_ok=True, symlinks=True, ignore=shutil.ignore_patterns(".tourniquet"))
        total = cli(clean, "index")["files"]
        for offset in range(0, total, 200):
            current = session.call("map", limit=200, offset=offset)
            session.process.stderr.readline()
            rebuilt = cli(clean, "map", "--limit", "200", "--offset", str(offset))
            current.pop("revision")
            rebuilt.pop("revision")
            assert current == rebuilt
    print("tool state n | round trip | refresh | query (p50/p95/p99 ms)")
    for key, rows in sorted(samples.items()):
        print(*key, len(rows), end="")
        for column in zip(*rows):
            print(" |", *(round(sorted(column)[math.ceil(len(rows)*p/100)-1]/1e6, 2)
                          for p in (50, 95, 99)), end="")
        print()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as clean:
        measure(Path(root), Path(clean))
