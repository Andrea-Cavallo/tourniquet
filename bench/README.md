# Benchmarks

Two scripts, for any JavaScript or TypeScript repository. They run nothing from it and need none of its dependencies.

```sh
blood build
npm install --prefix bench --no-save --ignore-scripts typescript@5.9.3
node bench/accuracy.mjs ./tourniquet <repository> --disputed 20 --missed 3
python3 -B bench/speed.py ./tourniquet <repository>
```

## Accuracy

`accuracy.mjs` indexes the repository in place (it adds `.tourniquet/`) and asks TypeScript's type checker what every call runs.

- **known:** calls for which TypeScript finds exactly one function or class with a body in the indexed files. Calls into packages that aren't installed, the language's own library and values typed only by an interface are left out.
- **right:** tourniquet says `resolved` and names that same definition. **Recall** is right / known.
- **listed:** tourniquet says `ambiguous`, and that definition is among its candidates.
- **disputed:** `resolved`, but to another function than TypeScript's. **Precision** is right / (right + disputed). Each one has to be read by hand: TypeScript believes annotations, which may name a wrapped function or a parent class.
- **variable:** `resolved` to a variable that holds something else. Counted as missed.
- **oneOfSeveral**, **unchecked:** `resolved` calls for which TypeScript knows several functions, or none. They prove nothing and are in neither figure.

## Speed

`speed.py` works on a temporary copy. Indexing: median of 5 runs. Queries: p50 / p95 for 20 random functions (fixed seed), `impact` at depth 3; CLI 2 runs each, MCP 5 runs each in one session. "After an edit" is the first question asked right after a file is written, 20 edits per tool. At the end the answers must equal those of a new index.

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
