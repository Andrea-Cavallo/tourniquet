"""Black-box CLI/MCP acceptance checks. Run after blood build, from the project root."""
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile
import threading

EXE = Path("tourniquet.exe" if os.name == "nt" else "tourniquet").resolve()
MODERN = "2026-07-28"
TOOLS = {"index", "map", "symbol", "search", "callers", "callees", "impact"}


def cli(root, *args):
    process = sp.run([EXE, *args, "--json"], cwd=root, capture_output=True, timeout=30)
    assert process.returncode in (0, 1), process.stderr
    return json.loads(process.stdout)


class Session:
    def __init__(self, root, version="2025-11-25", profile=False):
        self.version = version
        self.seq = 0
        self.profile = profile
        self.process = sp.Popen([EXE, "mcp"], cwd=root, stdin=sp.PIPE, stdout=sp.PIPE,
                                stderr=sp.PIPE, env=dict(os.environ, TOURNIQUET_PROFILE=str(int(profile))))

    def __enter__(self):
        self.timer = threading.Timer(900 if self.profile else 60, self.process.kill)
        self.timer.start()
        return self

    def __exit__(self, exc, *_):
        try:
            stdout, stderr = self.process.communicate(timeout=15)
            if not exc:
                assert self.process.returncode == 0 and not stdout and not stderr, (stdout, stderr)
        finally:
            self.timer.cancel()
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait()

    def request(self, method, notify=False, **params):
        if self.version == MODERN:
            params["_meta"] = {"io.modelcontextprotocol/protocolVersion": MODERN,
                               "io.modelcontextprotocol/clientCapabilities": {}}
        message = dict(jsonrpc="2.0", method=method, params=params)
        if not notify:
            self.seq += 1
            message["id"] = self.seq
        self.process.stdin.write(json.dumps(message).encode() + b"\n")
        self.process.stdin.flush()
        if notify:
            return
        response = json.loads(self.process.stdout.readline())
        assert response["jsonrpc"] == "2.0" and response["id"] == self.seq, response
        assert "result" in response, response
        result = response["result"]
        if self.version == MODERN:
            assert result["resultType"] == "complete", result
        return result

    def start(self):
        if self.version == MODERN:
            info = self.request("server/discover")["_meta"]["io.modelcontextprotocol/serverInfo"]
        else:
            result = self.request("initialize", protocolVersion=self.version, capabilities={},
                                  clientInfo=dict(name="acceptance", version="1"))
            assert result["protocolVersion"] == self.version
            info = result["serverInfo"]
            self.request("notifications/initialized", notify=True)
        assert info["name"] == "tourniquet"
        tools = self.request("tools/list")["tools"]
        assert len(tools) == 7 and {t["name"] for t in tools} == TOOLS
        for tool in tools:
            assert tool["inputSchema"]["type"] == "object"
            assert tool["annotations"]["readOnlyHint"] == (tool["name"] != "index")

    def call(self, tool, **arguments):
        result = self.request("tools/call", name=tool, arguments=arguments)
        assert not result.get("isError"), result
        return result["structuredContent"]


def check(root, version):
    def git(*args):
        sp.run(["git", *args], cwd=root, check=True, capture_output=True, timeout=15)

    git("init", "-q")
    source = root / "a.js"
    source.write_text("export function area(x) { return x }\n")
    (root / "b.js").write_text("import {area} from './a.js'; function use(x) { return area(x) }\n")
    (root / "load.js").write_text("function load(name) { return require(`./${name}.js`) }\n")
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.org", "-c", "commit.gpgsign=false",
        "-c", "core.hooksPath=.git/no-hooks", "commit", "-qm", "base")
    source.write_text("export function area(x) { return x*x }\n")
    with Session(root, version) as session:
        session.start()
        # The first question makes the index, which Git doesn't see.
        assert session.call("map")["total"] == 3
        status = sp.run(["git", "status", "--short"], cwd=root, check=True, capture_output=True, timeout=15)
        assert status.stdout.split() == [b"M", b"a.js"], status.stdout
        assert session.call("index")["updated"] == 0
        (root / "deep").mkdir()
        assert cli(root / "deep", "map") == cli(root, "map")
        note = sp.run([EXE, "map"], cwd=root / "deep", capture_output=True, timeout=30).stderr
        assert b"paths start from" in note, note
        assert session.call("index") == cli(root, "index")
        for tool, args in [("map", {"limmit": 1}), ("symbol", {}), ("search", {"query": 42}),
                           ("impact", {"diff": True, "target": "area"})]:
            error = session.request("tools/call", name=tool, arguments=args)
            assert error["isError"] and error["content"][0]["text"]
        page = session.call("map", limit=1)
        assert page == cli(root, "map", "--limit", "1") and page["next_offset"] == 1
        entry = page["files"][0]
        name = entry["symbols"][0].split()[1].split(":")[0]
        target = entry["path"] + "#" + name
        symbol = session.call("symbol", name=target, body=True)
        assert symbol == cli(root, "symbol", target, "--body") and symbol["total"] == 1
        impact = session.call("impact", target=target, depth=2)
        assert impact == cli(root, "impact", target, "--depth", "2")
        assert any(a["id"] == "b.js#use" and a["certain"] for a in impact["affected"])
        assert "load.js" in str(impact["possible_imports"])
        assert session.call("search", query="ara", glob=["a.js"]) == cli(root, "search", "ara", "--glob", "a.js")
        assert session.call("callers", target=target, possible=True) == cli(root, "callers", target, "--possible")
        assert session.call("callees", target="b.js#use") == cli(root, "callees", "b.js#use")
        assert session.call("impact", diff=True) == cli(root, "impact", "--diff")
        source.write_text("export function changed(x) { return x + 1 }\n")
        fresh = session.call("symbol", name="changed", body=True)
        assert fresh["total"] == 1 and fresh["outdated_files"] == 0
    assert fresh == cli(root, "symbol", "changed", "--body")
    print(version, "OK")


if __name__ == "__main__":
    for revision in ["2025-06-18", "2025-11-25", MODERN]:
        with tempfile.TemporaryDirectory() as directory:
            check(Path(directory), revision)
