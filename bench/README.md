# Benchmarks

Scripts for any JavaScript, TypeScript or Go repository. They run nothing from it; only the Go comparison needs its dependencies, which `go` downloads.

```sh
blood build
npm install --prefix bench --no-save --ignore-scripts typescript@5.9.3
node bench/accuracy.mjs ./tourniquet <repository> --disputed 20 --missed 3
python3 -B bench/accuracy_go.py ./tourniquet <repository> --disputed 20 --missed 3   # needs Go
python3 -B bench/speed.py ./tourniquet <repository>
```

## Results

Six public repositories, none of them used to develop tourniquet. One fix came from these runs: typeorm showed that `export type * from` wasn't read, and went from 47% to 58%.

| | pino | got | fastify | vue | eslint | typeorm |
| --- | --- | --- | --- | --- | --- | --- |
| Files / thousand lines | 176 / 20 | 183 / 83 | 309 / 86 | 534 / 180 | 1,538 / 560 | 3,639 / 308 |
| `resolved` calls that match TypeScript | 373 | 3,351 | 992 | 13,445 | 12,851 | 24,045 |
| `resolved` calls that don't | 0 | 0 | 0 | 7 | 0 | 0 |
| Known calls resolved | 92% | 86% | 80% | 91% | 83% | 58% |
| … or listed as ambiguous | 92% | 92% | 81% | 92% | 87% | 61% |
| Full index | 0.12 s | 0.48 s | 0.44 s | 1.3 s | 1.2 s | 2.7 s |
| Index update, one file edited | 0.13 s | 0.40 s | 0.35 s | 0.90 s | 1.0 s | 1.7 s |
| `callers` over MCP, p50 / p95 | 1.1 / 1.8 ms | 1.3 / 2.5 ms | 1.3 / 1.6 ms | 1.6 / 3.1 ms | 2.2 / 2.7 ms | 4.3 / 10 ms |
| `impact` over MCP, p50 / p95 | 1.2 / 8.3 ms | 1.9 / 5.8 ms | 2.1 / 13 ms | 3.8 / 24 ms | 4.1 / 6.9 ms | 9.4 / 284 ms |
| `callers` right after an edit, p50 / p95 | 22 / 33 ms | 48 / 61 ms | 37 / 41 ms | 168 / 179 ms | 91 / 100 ms | 318 / 341 ms |
| `callers` from the CLI, p50 / p95 | 14 / 19 ms | 14 / 21 ms | 15 / 22 ms | 24 / 30 ms | 49 / 60 ms | 132 / 233 ms |
| Peak memory, index / MCP | 47 / 68 MB | 112 / 155 MB | 124 / 172 MB | 243 / 312 MB | 213 / 275 MB | 416 / 531 MB |
| Index / source size | 2.8 / 0.5 MB | 11 / 2.6 MB | 12 / 2.5 MB | 39 / 5.3 MB | 26 / 14 MB | 79 / 11 MB |

- **Known calls** are those for which TypeScript 5.9.3 finds exactly one function or class in the repository. Without installed dependencies many calls have no known target: 407 in pino, 41,626 in typeorm.
- **The 7 in vue** were read by hand: `computed` is a wrapper declared as `typeof` the function it wraps. TypeScript names the wrapped function, tourniquet the wrapper, which is what runs.
- **What is missed** is mostly methods on parameters and results whose class only a type or an interface tells. They are reported as unresolved or ambiguous, not left out.
- Windows 11, Intel i7-14700KF, 64 GB, SSD, Blood 0.0.28, December 2026. On Linux and macOS every question still checks all files, so answers take longer; not measured yet.

**Go**, against the compiler's own type checker (`go/types`, Go 1.27.5), on six more public repositories. Two fixes came from these runs, after 14 `resolved` calls turned out wrong: 13 in grpc-go, 1 in gin. The table is from after the fixes.

| | cobra | gin | fzf | caddy | grpc-go | prometheus |
| --- | --- | --- | --- | --- | --- | --- |
| Go files / thousand lines | 36 / 17 | 105 / 27 | 94 / 38 | 442 / 145 | 1,105 / 370 | 790 / 437 |
| `resolved` calls that match `go/types` | 2,207 | 3,480 | 3,289 | 10,287 | 34,773 | 38,249 |
| `resolved` calls that don't | 0 | 0 | 0 | 0 | 0 | 0 |
| Known calls resolved | 100% | 97% | 96% | 99.5% | 99.9% | 87% |
| … or listed as ambiguous | 100% | 99% | 99.9% | 99.9% | 100% | 99.9% |
| Full index | 0.07 s | 0.13 s | 0.17 s | 0.52 s | 2.0 s | 4.1 s |
| Index update, one file edited | 0.08 s | 0.11 s | 0.15 s | 0.37 s | 1.1 s | 1.3 s |
| `callers` over MCP, p50 / p95 | 1.1 / 1.4 ms | 2.2 / 3.3 ms | 1.2 / 1.5 ms | 1.3 / 1.8 ms | 1.8 / 3.7 ms | 1.7 / 4.3 ms |
| `callers` right after an edit, p50 / p95 | 22 / 42 ms | 26 / 40 ms | 39 / 49 ms | 37 / 49 ms | 103 / 122 ms | 122 / 144 ms |
| Peak memory, index / MCP | 27 / 52 MB | 43 / 78 MB | 48 / 89 MB | 130 / 186 MB | 322 / 418 MB | 427 / 578 MB |

- **Known calls** run exactly one function or method of the repository. Calls through an interface are counted apart: the interface's method is among the candidates in 13,704 of 14,252.
- **Prometheus** defines its labels three times, one per build tag, so 5,763 calls are ambiguous. Its speed and memory include 272 JavaScript and TypeScript files.

Still to measure:

- [ ] Tokens on other tasks, such as changing code, and with other agents.
- [ ] `watch` on Linux and macOS, and three different MCP hosts.

## Accuracy

`accuracy.mjs` indexes the repository in place (it adds `.tourniquet/`) and asks TypeScript's type checker what every call runs.

- **known:** calls for which TypeScript finds exactly one function or class with a body in the indexed files. Calls into packages that aren't installed, the language's own library and values typed only by an interface are left out.
- **right:** tourniquet says `resolved` and names that same definition. **Recall** is right / known.
- **listed:** tourniquet says `ambiguous`, and that definition is among its candidates.
- **disputed:** `resolved`, but to another function than TypeScript's. **Precision** is right / (right + disputed). Each one has to be read by hand: TypeScript believes annotations, which may name a wrapped function or a parent class.
- **variable:** `resolved` to a variable that holds something else. Counted as missed.
- **oneOfSeveral**, **unchecked:** `resolved` calls for which TypeScript knows several functions, or none. They prove nothing and are in neither figure.

### Go

`accuracy_go.py` does the same with `go/types`, through `gotruth.go`, for the build of the system it runs on: files left out by build tags aren't compared.

- **known**, **right**, **listed**, **disputed:** as above, for calls that run exactly one function or method of the repository.
- **interface:** calls through an interface of the repository. **interface_listed:** tourniquet doesn't say `resolved` and has the interface's method among the candidates. A `resolved` one is disputed.
- A call into another module or the standard library is disputed too if tourniquet resolves it to a definition of the repository.

## Speed

`speed.py` works on a temporary copy. Indexing: median of 5 runs. Queries: p50 / p95 for 20 random functions (fixed seed), `impact` at depth 3; CLI 2 runs each, MCP 5 runs each in one session. "After an edit" is the first question asked right after a file is written, 20 edits per tool. At the end the answers must equal those of a new index.

## Tokens

`tokens.py` starts Claude Code sessions and **uses your account**: the 40 below would cost about 1.50 USD at API prices. `<clones>` holds got, fastify, vue, eslint and typeorm at the commits below.

```sh
python3 -B bench/tokens.py run ./tourniquet bench/questions.json <clones> <results>
python3 -B bench/tokens.py report bench/questions.json <results>
```

- **Questions:** `questions.mjs 20270115 4` drew four functions from each repository, with 3 to 12 callers according to TypeScript. Half have a name that appears over 100 times, the others at most 40; fastify has only one of the first kind, so 9 and 11 in all. pino was left out before drawing, with 5 suitable functions.
- **Sessions:** one with Read, Grep and Glob (A), one with the same tools plus tourniquet, already indexed (B). Same prompt, which doesn't mention tourniquet, no user settings, alternating order.
- **Tokens read while exploring:** size of the last request minus the first. It leaves out what tourniquet adds to the first request, about 1,300 tokens. **Input tokens:** sum over all requests, cache included. **p:** two-sided paired permutation test.
- Questions, measures and rules were fixed before the first session. All 40 finished; none was repeated or dropped.
- **One correction:** in question 12 the same function is assigned to `_.reduceRight` and `_.foldr`, and another one to `_.reduce`, `_.foldl` and `_.inject`. A used different names from TypeScript and was right, so `aliases`, added by hand to `questions.json`, accepts them all, for both.

| | A | B | | p |
| --- | --- | --- | --- | --- |
| Tokens read while exploring | 5,078 | 2,621 | -48% | 0.004 |
| – common names (9) | 6,506 | 3,646 | -44% | 0.130 |
| – rare names (11) | 3,911 | 1,782 | -54% | 0.013 |
| Input tokens | 28,251 | 29,095 | +3% | 0.775 |
| Output tokens | 995 | 876 | -12% | 0.053 |
| Tool calls | 2.75 | 2.60 | -5% | 0.744 |
| Seconds | 9.8 | 10.0 | +2% | 0.713 |
| Cost, USD, as run | 0.042 | 0.033 | -21% | < 0.001 |
| Cost, USD, cold start | 0.059 | 0.053 | -9% | 0.161 |

**Cold start** charges what the first request read from the cache as if it had been written (4 instead of 0.10 USD per million tokens). The sessions ran 8 at a time, one after the other, so the real figure is the best case and this one the worst.

The total doesn't fall because of tourniquet's own instructions and tool definitions, and because in 19 of 20 sessions the agent also ran a text search to confirm the answer. This is one kind of question, one model (Claude Sonnet 5.6 in Claude Code 2.1.356) and one session per question. Writing code was not measured.

An earlier run on another build, with 20 questions on npm's source, gave -42% (p = 0.003), +8% input tokens and -19% cost (p = 0.052).

## Repositories

Chosen before measuring. The first six were never used to develop tourniquet; the others guided the work on following objects, so their figures say less.

| Repository | Commit | Used for |
| --- | --- | --- |
| pinojs/pino | `ff02c941690e819ddef49ced3753da532b4497aa` | results |
| sindresorhus/got | `4167819633e1f340d1279e35a9996676dcbbc35f` | results |
| fastify/fastify | `cacaf30e2d2b7e476baa06760ccf9aea4cd1d49a` | results |
| vuejs/core | `c1031d139e39c0fded91ce4a8bb71c7d2b07c5ae` | results |
| eslint/eslint | `5d8fccdefa5ff47d0c5afa601015806a35fb78d1` | results |
| typeorm/typeorm | `79e160537a6ad7afd1f356599c24b99eaef87322` | results |
| tj/commander.js | `6d7d1143f1a681dae2116f216cf255212a6208f8` | development |
| koajs/koa | `573597e51e5b7af56bcc3b3fde376bd10e96b81d` | development |
| honojs/hono | `62afa2ad9d617db720ba97a1bec20aa75116f615` | development |
| nestjs/nest | `916bf6b4071fd869977e566ea4a78a8410bdd0d8` | development |
| mrdoob/three.js | `7b4ee9e12a5589b0fac0c9be5f73f5c7acf4c8ef` | development |
| sveltejs/svelte | `1ead99a38e67055c944c0eef58c4d2a7d51223e3` | development |

One exception: the first run on typeorm showed that `export type * from` was not read, a gap in the TypeScript grammar that also affected nest. Fixing it took typeorm's recall from 46.9% to 57.8%. Nothing else was changed after seeing the six.

Development figures (right, disputed, recall, recall with candidates): commander 1,885, 0, 38.0%, 91.9% · koa 289, 0, 85.3%, 99.1% · hono 1,938, 0, 96.0%, 96.3% · nest 21,130, 0, 82.9%, 92.7% · three.js 54,908, 1, 74.0%, 84.0% · svelte 9,616, 0, 90.6%, 92.0%.

### Go

Split before measuring: the first six were not used to write the Go support.

| Repository | Commit | Used for |
| --- | --- | --- |
| spf13/cobra | `7e347144575b042e329f09a3d14110197f6d293a` | results |
| gin-gonic/gin | `83c3daf63456e7c05774e27678c345cad2f11a8d` | results |
| junegunn/fzf | `f344eab223f217f3ab2bad8005c4eedb19a96634` | results |
| caddyserver/caddy | `924e3b48b230200990ddb96c48912d2a6cff21b9` | results |
| grpc/grpc-go | `93cbd02ef0056012c2792dfe6bde56e3a7826c1d` | results |
| prometheus/prometheus | `4b63a2068d41021cbf1f57fed9f39d8f4a1f4d60` | results |
| spf13/viper | `15bdf584bbf4b13f4234e0e8c196235b4898da7d` | development |
| hashicorp/raft | `2acdff9d79e3242acdf7ed1e9a556e1f7f5024e8` | development |
| charmbracelet/bubbletea | `a3809272b962132444722821c814d0facdb68e4d` | development |
| gohugoio/hugo | `d08855cd6650a8efb88365317b5657929e6d4952` | development |

The first run on the six had 14 disputed calls, all real mistakes, fixed afterwards. In grpc-go, 13 calls went to a nested module that `replace` doesn't cover, so Go downloads a published version. In gin, one call through an interface defined once per build tag was `resolved`. The published figures are from the second run, so for these two cases they say less.

Development figures (right, disputed, recall, recall with candidates): viper 1,046, 0, 100%, 100% · raft 4,455, 0, 99.7%, 100% · bubbletea 2,047, 0, 99.8%, 100% · hugo 22,659, 0, 99.9%, 99.97%. `go list` failed on one nested module in viper and one in hugo, whose calls aren't all compared.
