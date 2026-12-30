"""Tokens an agent spends on the same questions with text search only (A) and with tourniquet too (B).

python3 -B bench/tokens.py run <tourniquet> <questions.json> <folder of clones> <results>
python3 -B bench/tokens.py report <questions.json> <results>

`run` starts two Claude Code sessions for each question and uses your account. It never repeats a finished one.
"""
import concurrent.futures as futures
import json
import os
import random
import re
import shutil
import subprocess
import sys

MODEL, LANES, LIMIT_USD, LIMIT_SECONDS = "sonnet", 8, "0.6", 400
INPUT = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
PROMPT = (
    "In this repository, which functions directly call the function `{name}` defined at {file}:{line}? "
    "For a call inside an anonymous callback, give the nearest enclosing named function. "
    "List each caller as path#function. Do not modify anything. "
    "Finish with one line: ANSWER: followed by a JSON array of strings."
)


def load(path):
    with open(path, encoding="utf8") as f:
        return json.load(f)


def events(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf8") as f:
        return [json.loads(line) for line in f if line.startswith("{")]


def result_of(log):
    found = [e for e in log if e["type"] == "result"]
    return found[-1] if found and not found[-1].get("is_error") else None


def prepare(exe, repositories, clones, work):
    for name in repositories:
        for arm in "AB":
            to = os.path.join(work, arm, name)
            if not os.path.exists(to):
                shutil.copytree(os.path.join(clones, name), to, ignore=shutil.ignore_patterns(".tourniquet"))
        subprocess.run([exe, "index"], cwd=os.path.join(work, "B", name), check=True, stdout=subprocess.DEVNULL)


def ask(exe, question, arm, work, log):
    command = [shutil.which("claude") or "claude", "-p", PROMPT.format(**question), "--model", MODEL, "--setting-sources", "", "--strict-mcp-config",
               "--disable-slash-commands", "--no-session-persistence", "--tools", "Read,Grep,Glob",
               "--output-format", "stream-json", "--verbose", "--max-budget-usd", LIMIT_USD]
    if arm == "B":
        server = {"mcpServers": {"tourniquet": {"command": exe, "args": ["mcp"]}}}
        command += ["--mcp-config", json.dumps(server), "--allowedTools", "mcp__tourniquet"]
    try:
        text = subprocess.run(command, cwd=os.path.join(work, arm, question["repository"]), capture_output=True, text=True,
                              encoding="utf8", timeout=LIMIT_SECONDS, stdin=subprocess.DEVNULL).stdout
    except subprocess.TimeoutExpired:
        text = ""
    with open(log, "w", encoding="utf8") as f:
        f.write(text)


def run(exe, questions_path, clones, results):
    exe, questions = os.path.abspath(exe), load(questions_path)
    work, asked = os.path.join(results, "work"), os.path.join(results, "questions.json")
    keys = ("repository", "name", "file", "line")
    os.makedirs(results, exist_ok=True)
    # Logs are numbered by question, so one folder holds one list.
    if os.path.exists(asked) and [[q[k] for k in keys] for q in load(asked)] != [[q[k] for k in keys] for q in questions]:
        sys.exit(f"{results} holds the answers to other questions: use another folder")
    shutil.copyfile(questions_path, asked)
    prepare(exe, sorted({q["repository"] for q in questions}), clones, work)
    stopped = []

    def job(item):
        i, arm = item
        log = os.path.join(results, f"{i}_{arm}.jsonl")
        if stopped or result_of(events(log)):
            return
        ask(exe, questions[i], arm, work, log)
        done = result_of(events(log))
        print(i, arm, questions[i]["name"], "ok" if done else "FAILED", flush=True)
        # A usage limit fails every later session too: stop, and run again later.
        if not done and any("limit" in str(e.get("result")) for e in events(log) if e["type"] == "result"):
            stopped.append(True)

    jobs = [(i, arm) for i in range(len(questions)) for arm in ("AB" if i % 2 else "BA")]
    with futures.ThreadPoolExecutor(LANES) as pool:
        list(pool.map(job, jobs))


def caller(text):
    """path#Class.method, ./path:12#method() and path#method are the same caller."""
    path, _, name = text.replace("\\", "/").strip().removeprefix("./").partition("#")
    name = re.sub(r"[(:].*", "", name).replace("#", "").strip()
    parts = [p for p in re.split(r"[.\s]", name) if p]
    return re.sub(r":\d+(-\d+)?$", "", path) + "#" + (parts[-1] if parts else "")


def read(question, log):
    result = result_of(log)
    if not result:
        return None
    context, tools = {}, []
    for event in log:
        if event["type"] == "assistant":
            message = event["message"]
            context[message["id"]] = sum(message["usage"].get(k) or 0 for k in INPUT)
            tools += [c["name"].removeprefix("mcp__tourniquet__") for c in message["content"] if c["type"] == "tool_use"]
    sizes = list(context.values())
    answer = re.search(r"\[.*\]", result["result"].split("ANSWER:")[-1], re.S)
    try:
        got = {caller(x) for x in json.loads(answer[0])} if answer else set()
    except ValueError:
        got = set()
    # One function assigned to several names: any of them is right.
    got = {question.get("aliases", {}).get(x, x) for x in got}
    expected = {caller(x) for x in question["callers"]}
    return {
        "input tokens": sum(result["usage"][k] for k in INPUT), "tokens read while exploring": sizes[-1] - sizes[0],
        "output tokens": result["usage"]["output_tokens"], "tool calls": len(tools), "cost, USD": result["total_cost_usd"],
        "seconds": result["duration_ms"] / 1000, "missed": sorted(expected - got), "extra": sorted(got - expected), "tools": tools,
    }


def chance(differences):
    """Two-sided paired permutation test: how often random signs give a difference this large."""
    seen, rng = abs(sum(differences)), random.Random(1)
    return sum(abs(sum(d * rng.choice((1, -1)) for d in differences)) >= seen - 1e-9 for _ in range(20000)) / 20000


def report(questions_path, results):
    questions = load(questions_path)
    rows = [(q, *(read(q, events(os.path.join(results, f"{i}_{arm}.jsonl"))) for arm in "AB")) for i, q in enumerate(questions)]
    pairs = [r for r in rows if r[1] and r[2]]
    if not pairs:
        sys.exit("no finished pair of sessions")
    print(f"{len(pairs)} of {len(questions)} pairs finished")
    for stratum in ("all", "common", "rare"):
        chosen = [r for r in pairs if stratum in ("all", r[0]["stratum"])]
        if not chosen:
            continue
        print(f"\n{stratum}, {len(chosen)} questions: mean A -> mean B")
        for key in ("tokens read while exploring", "input tokens", "output tokens", "tool calls", "seconds", "cost, USD"):
            a, b = ([r[n][key] for r in chosen] for n in (1, 2))
            less = sum(y < x for x, y in zip(a, b))
            print(f"  {key}: {sum(a) / len(a):,.3f} -> {sum(b) / len(b):,.3f} ({sum(b) / max(sum(a), 1e-9) - 1:+.0%}),"
                  f" lower in {less}, p = {chance([y - x for x, y in zip(a, b)]):.3f}")
    for n, arm in ((1, "A"), (2, "B")):
        good = sum(not r[n]["missed"] and not r[n]["extra"] for r in pairs)
        print(f"\n{arm}: {good} exact answers, {sum(len(r[n]['missed']) for r in pairs)} callers missed, {sum(len(r[n]['extra']) for r in pairs)} extra")
    for i, (q, *arms) in enumerate(rows):
        print(f"\n{i} {q['repository']} {q['stratum']} {q['name']} {q['file']}:{q['line']}")
        for arm, r in zip("AB", arms):
            print(f"  {arm}", "failed" if not r else f"{r['tokens read while exploring']} {r['input tokens']} {' '.join(r['tools'])}"
                  + (f" MISSED {r['missed']}" if r["missed"] else "") + (f" EXTRA {r['extra']}" if r["extra"] else ""))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    mode, *rest = sys.argv[1:] or [""]
    if mode == "run" and len(rest) == 4:
        run(*rest)
    elif mode == "report" and len(rest) == 2:
        report(*rest)
    else:
        sys.exit(__doc__)
