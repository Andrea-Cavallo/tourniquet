"""Compares every call in a Go repository with what go/types says is called.

python3 -B bench/accuracy_go.py <tourniquet> <repository> [--disputed N] [--missed N] [--truth FILE]
Needs Go. `--truth` keeps what gotruth.go printed, to use it again.
"""
import argparse, collections, json, os, pathlib, sqlite3, subprocess, sys

args = argparse.ArgumentParser()
args.add_argument("exe"); args.add_argument("root"); args.add_argument("--truth")
args.add_argument("--disputed", type=int, default=0); args.add_argument("--missed", type=int, default=0)
a = args.parse_args()
root = pathlib.Path(a.root).resolve()
subprocess.run([os.path.abspath(a.exe), "index"], cwd=root, check=True, stdout=subprocess.DEVNULL)
if a.truth and os.path.exists(a.truth): text = open(a.truth, encoding="utf-8").read()
else:
    text = subprocess.run(["go", "run", str(pathlib.Path(__file__).with_name("gotruth.go")), str(root)], check=True, stdout=subprocess.PIPE).stdout.decode("utf-8")
    if a.truth: open(a.truth, "w", encoding="utf-8").write(text)

db = sqlite3.connect(root / ".tourniquet/index.db")
symbols = {row[0]: row[1:] for row in db.execute("SELECT id, path, name, kind, start_line, end_line FROM symbols")}
files = {row[0] for row in db.execute("SELECT path FROM files WHERE language = 'go'")}
rows = collections.defaultdict(list)
for path, start, end, status, method, target in db.execute("SELECT path, start_byte, end_byte, status, method, target FROM relations WHERE kind = 'call'"):
    rows[path, start, end].append((status, method, target))
db.close()

def same(target, t):
    """The symbol that starts where go/types says the function is."""
    path, name, _, line, _ = symbols[target]
    return path == t["target"] and name == t["name"] and line == t["line"]

count, missed, examples, disputed = collections.Counter(), collections.Counter(), collections.defaultdict(list), []
sources = {}
def where(t):
    if t["file"] not in sources: sources[t["file"]] = (root / t["file"]).read_bytes()
    s = sources[t["file"]]
    return f'{t["file"]}:{s[:t["start"]].count(10) + 1} {" ".join(s[t["start"]:t["end"]].decode("utf-8", "replace").split())[:90]}'
for t in map(json.loads, text.splitlines()):
    if t["file"] not in files or ("target" in t and t["target"] not in files): continue
    found = rows.get((t["file"], t["start"], t["end"]), [])
    status, method, target = found[0] if found else ("not recorded", "", None)
    count["calls"] += 1
    kind = t["kind"]
    resolved = status == "resolved"
    if kind == "function":
        count["known"] += 1
        if resolved and same(target, t): count["right"] += 1; continue
        if any(x[2] and same(x[2], t) for x in found): count["listed"] += 1
    elif kind == "interface":
        count["interface"] += 1
        if not resolved and any(x[2] and same(x[2], t) for x in found): count["interface_listed"] += 1; continue
    if resolved and not (kind == "variable" and symbols[target][2] == "variable"):
        count["disputed"] += 1
        disputed.append(f'{where(t)} [{method}] -> {target}   go/types: {kind} {t.get("target")}:{t.get("line")}')
    elif kind in ("function", "interface"):
        key = f"{kind} {status}/{method}"
        missed[key] += 1; examples[key].append(f'{where(t)} -> {t["target"]}:{t["line"]}')
share = lambda x, y: round(100 * x / y, 2) if y else None
print(root.name, "files", len(files), *(f"{k} {v}" for k, v in count.items()), "precision", share(count["right"], count["right"] + count["disputed"]),
      "recall", share(count["right"], count["known"]), "with candidates", share(count["right"] + count["listed"], count["known"]))
for line in disputed[: a.disputed]: print("  DISPUTED", line)
if a.missed:
    for key, n in missed.most_common():
        print(f"  {n}  {key}")
        for i in range(min(a.missed, len(examples[key]))): print("       ", examples[key][i * len(examples[key]) // min(a.missed, len(examples[key]))])
