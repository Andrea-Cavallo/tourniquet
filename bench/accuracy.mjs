// Compares every call in a repository with what TypeScript's type checker says is called.
// node bench/accuracy.mjs <tourniquet> <repository> [--disputed N] [--missed N] [--json]
// Needs Node 22.13+ and `npm install --prefix bench --no-save typescript@5.9.3`.
import { execFileSync } from 'node:child_process';
import { DatabaseSync } from 'node:sqlite';
import fs from 'node:fs';
import path from 'node:path';
import ts from 'typescript';

const [exe, dir, ...flags] = process.argv.slice(2);
if (!dir) { console.error('usage: node bench/accuracy.mjs <tourniquet> <repository> [--disputed N] [--missed N] [--json]'); process.exit(2); }
const option = name => flags.includes(name) ? +flags[flags.indexOf(name) + 1] : 0;
const root = path.resolve(dir);
execFileSync(path.resolve(exe), ['index'], { cwd: root, stdio: ['ignore', 'ignore', 'inherit'] });

const db = new DatabaseSync(path.join(root, '.tourniquet/index.db'), { readOnly: true });
const files = db.prepare('SELECT path FROM files').all().map(f => f.path);
const symbols = new Map(db.prepare('SELECT id, path, kind, start_byte, end_byte FROM symbols').all().map(s => [s.id, s]));
// An ambiguous call has one row for each candidate.
const relations = Map.groupBy(db.prepare("SELECT * FROM relations WHERE kind = 'call'").all(), r => `${r.path} ${r.start_byte} ${r.end_byte}`);

// The repository's own path aliases and module settings, but never its strictness or emit settings.
const configFile = path.join(root, 'tsconfig.json');
const configured = fs.existsSync(configFile)
  ? ts.parseJsonConfigFileContent({ ...ts.readConfigFile(configFile, ts.sys.readFile).config, files: [], include: [] }, ts.sys, root).options : {};
const { paths, pathsBasePath, baseUrl, module = 199, moduleResolution = 99, customConditions, experimentalDecorators } = configured;
const program = ts.createProgram(files.map(f => path.join(root, f)), {
  paths, pathsBasePath, baseUrl, module, moduleResolution, customConditions, experimentalDecorators,
  allowJs: true, checkJs: false, noEmit: true, maxNodeModuleJsDepth: 9, target: 99, types: [], skipLibCheck: true, jsx: 1, allowImportingTsExtensions: true,
});
const checker = program.getTypeChecker();
const relative = f => path.relative(root, f).replaceAll('\\', '/');
const source = p => program.getSourceFile(path.join(root, p).replaceAll('\\', '/'));

// tourniquet counts UTF-8 bytes, TypeScript UTF-16 units.
const offsets = new Map();
function byte(sf, position) {
  if (!offsets.has(sf)) {
    const raw = fs.readFileSync(sf.fileName), bom = raw[0] === 0xef && raw[1] === 0xbb ? 3 : 0;
    let table = null;
    if (raw.length !== sf.text.length) {
      table = new Uint32Array(sf.text.length + 1); table[0] = bom;
      for (let i = 0; i < sf.text.length; i++) {
        const c = sf.text.charCodeAt(i), low = c >= 0xdc00 && c < 0xe000, high = c >= 0xd800 && c < 0xdc00;
        table[i + 1] = table[i] + (c < 0x80 ? 1 : c < 0x800 ? 2 : high || low ? 2 : 3);
      }
    }
    offsets.set(sf, table);
  }
  const table = offsets.get(sf);
  return table ? table[position] : position;
}

/** The functions and classes with a body that a call can run, as far as TypeScript knows. */
function targets(node) {
  const found = new Set(), type = checker.getTypeAtLocation(node.expression);
  for (const s of [...type.getCallSignatures(), ...type.getConstructSignatures()]) { const d = s.getDeclaration(); if (d) found.add(d); }
  for (const d of type.symbol?.declarations ?? []) if (ts.isClassLike(d) || ts.isFunctionLike(d)) found.add(d);
  if (!found.size) {
    let symbol = checker.getSymbolAtLocation(ts.isPropertyAccessExpression(node.expression) ? node.expression.name : node.expression);
    if (symbol && symbol.flags & ts.SymbolFlags.Alias) symbol = checker.getAliasedSymbol(symbol);
    for (const d of symbol?.declarations ?? []) found.add(d);
  }
  // A declaration file says what exists, not which code runs.
  const solid = [...found].filter(d => !d.getSourceFile().isDeclarationFile && !(d.flags & ts.NodeFlags.Ambient) && (ts.isClassLike(d) || (ts.isFunctionLike(d) && d.body)));
  return [...new Set(solid.map(d => ts.isConstructorDeclaration(d) ? d.parent : d))];
}

/** Whether a declaration is the indexed symbol. */
function same(d, want) {
  const sf = d.getSourceFile();
  // TypeScript reads two copies of the same package version once.
  if (relative(sf.fileName) !== want.path && sf.text !== source(want.path)?.text) return false;
  // The symbol starts at the function, or at what gives it its name: `x = `, `x: `, `static`.
  if (d.name && byte(sf, d.getStart(sf)) <= want.start_byte && want.start_byte <= byte(sf, d.name.getStart(sf)) && byte(sf, d.end) <= want.end_byte) return true;
  for (let n = d; n; n = n.parent) {
    if (n !== d && (ts.isFunctionLike(n) || ts.isClassLike(n) || ts.isBlock(n))) return false;
    if (byte(sf, n.getStart(sf)) === want.start_byte) return byte(sf, d.end) <= want.end_byte;
  }
  return false;
}

/** How a call is written, to see which forms are missed. */
function shape(node) {
  const e = node.expression, kind = ts.isNewExpression(node) ? 'new ' : '';
  if (ts.isIdentifier(e)) return kind + 'name()';
  if (e.kind === ts.SyntaxKind.SuperKeyword) return 'super()';
  if (!ts.isPropertyAccessExpression(e)) return kind + ts.SyntaxKind[e.kind];
  const o = e.expression;
  if (o.kind === ts.SyntaxKind.ThisKeyword) return kind + 'this.name()';
  if (o.kind === ts.SyntaxKind.SuperKeyword) return 'super.name()';
  if (ts.isIdentifier(o)) {
    const d = checker.getSymbolAtLocation(o)?.declarations?.[0];
    return `${kind}${d ? ts.SyntaxKind[d.kind] : '?'}.name()`;
  }
  if (ts.isPropertyAccessExpression(o)) return kind + (o.expression.kind === ts.SyntaxKind.ThisKeyword ? 'this.x.name()' : 'a.b.name()');
  return `${kind}${ts.SyntaxKind[o.kind]}.name()`;
}

const indexed = new Set(files), count = { calls: 0, known: 0, right: 0, disputed: 0, found: 0, listed: 0, oneOfSeveral: 0, variable: 0, unchecked: 0 };
const missed = {}, disputed = [], examples = {};
for (const p of files) {
  const sf = source(p);
  if (!sf) continue;
  const visit = node => {
    ts.forEachChild(node, visit);
    if (!ts.isCallExpression(node) && !ts.isNewExpression(node)) return;
    if (node.expression.kind === ts.SyntaxKind.ImportKeyword) return;
    count.calls++;
    const rows = relations.get(`${p} ${byte(sf, node.getStart(sf))} ${byte(sf, node.end)}`), found = rows?.[0], resolved = found?.status === 'resolved';
    const truth = targets(node), inside = truth.filter(d => indexed.has(relative(d.getSourceFile().fileName)));
    const where = `${p}:${sf.getLineAndCharacterOfPosition(node.expression.end).line + 1} ${node.expression.getText(sf).replace(/\s+/g, ' ').slice(-60)}`;
    if (!truth.length) { if (resolved) count.unchecked++; return; }
    const names = inside.map(d => relative(d.getSourceFile().fileName) + ':' + (d.getSourceFile().getLineAndCharacterOfPosition(d.getStart()).line + 1));
    // `right`: the one function that TypeScript knows. When it knows several, picking one proves nothing.
    let right = false;
    if (resolved) {
      const want = symbols.get(found.target);
      right = truth.some(d => same(d, want));
      if (right && truth.length > 1) { count.oneOfSeveral++; right = false; }
      else if (right) count.right++;
      // A variable that holds something else is what the call names, not what it runs.
      else if (want.kind === 'variable') count.variable++;
      else { count.disputed++; disputed.push(`${where} [${found.method}] -> ${found.target}   TypeScript: ${names}`); }
    }
    if (truth.length !== 1 || inside.length !== 1) return;
    count.known++;
    if (right) { count.found++; return; }
    if (rows?.some(r => r.target && same(truth[0], symbols.get(r.target)))) count.listed++;
    const key = `${found ? `${found.status}/${found.method}` : 'not recorded'}  ${shape(node)}`;
    missed[key] = (missed[key] ?? 0) + 1;
    (examples[key] ??= []).push(`${where} -> ${names}`);
  };
  visit(sf);
}
const percent = (a, b) => b ? +(100 * a / b).toFixed(2) : null;
const summary = { repository: path.basename(root), files: files.length, typescript: ts.version, ...count, precision: percent(count.right, count.right + count.disputed), recall: percent(count.found, count.known), recallWithCandidates: percent(count.found + count.listed, count.known) };
if (flags.includes('--json')) console.log(JSON.stringify({ ...summary, missed, disputed }));
else {
  console.log(Object.entries(summary).map(([k, v]) => `${k} ${v}`).join('  '));
  for (const l of disputed.slice(0, option('--disputed'))) console.log('  DISPUTED', l);
  if (option('--missed')) for (const [k, n] of Object.entries(missed).sort((a, b) => b[1] - a[1]).slice(0, 25)) {
    console.log(`  ${n}  ${k}`);
    const list = examples[k];
    for (let i = 0; i < option('--missed') && i < list.length; i++) console.log('       ', list[Math.floor(i * list.length / option('--missed')) % list.length].slice(0, 220));
  }
}
