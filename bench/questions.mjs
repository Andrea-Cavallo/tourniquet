// Draws the questions for bench/tokens.py. The expected answers come from TypeScript, never from tourniquet.
// node bench/questions.mjs <seed> <per repository> <repository>... > questions.json
// Needs git, Node 22+ and `npm install --prefix bench --no-save typescript@5.9.3`.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import ts from 'typescript';

const [start, count, ...dirs] = process.argv.slice(2);
if (!dirs.length) { console.error('usage: node bench/questions.mjs <seed> <per repository> <repository>...'); process.exit(2); }
let seed = +start;
const random = () => (seed = (seed * 48271) % 2147483647) / 2147483647;

// The name of a function with a body, or null for an anonymous one.
const named = node => {
  if (!ts.isFunctionLike(node) || !node.body) return null;
  if (ts.isConstructorDeclaration(node)) return 'constructor';
  if (node.name) return node.name.getText();
  let parent = node.parent;
  while (parent && ts.isParenthesizedExpression(parent)) parent = parent.parent;
  if (ts.isVariableDeclaration(parent) && ts.isIdentifier(parent.name)) return parent.name.text;
  if (ts.isPropertyAssignment(parent) || ts.isPropertyDeclaration(parent)) return parent.name.getText();
  if (ts.isBinaryExpression(parent) && parent.right === node && ts.isPropertyAccessExpression(parent.left)) return parent.left.name.text;
  return null;
};
const enclosing = node => {
  for (let parent = node.parent; parent; parent = parent.parent) { const name = named(parent); if (name) return name; }
  return null;
};

const program_of = (root, files) => {
  const config = path.join(root, 'tsconfig.json');
  const { paths, pathsBasePath, baseUrl, module = 199, moduleResolution = 99, customConditions } = fs.existsSync(config)
    ? ts.parseJsonConfigFileContent({ ...ts.readConfigFile(config, ts.sys.readFile).config, files: [], include: [] }, ts.sys, root).options : {};
  return ts.createProgram(files.map(f => path.join(root, f)), {
    paths, pathsBasePath, baseUrl, module, moduleResolution, customConditions,
    allowJs: true, checkJs: false, noEmit: true, maxNodeModuleJsDepth: 9, target: 99, types: [], skipLibCheck: true, jsx: 1, allowImportingTsExtensions: true,
  });
};

const candidates = root => {
  const files = execFileSync('git', ['ls-files'], { cwd: root, encoding: 'utf8', maxBuffer: 1e8 }).split('\n')
    .filter(f => /\.([cm]?[jt]s|[jt]sx)$/.test(f) && !/\.d\.[cm]?ts$|\.min\.js$/.test(f));
  const program = program_of(root, files), checker = program.getTypeChecker();
  const found = new Map(), words = new Map();
  for (const file of files) {
    const source = program.getSourceFile(path.join(root, file).replaceAll('\\', '/'));
    if (!source) continue;
    for (const word of source.text.match(/[\w$]+/g) ?? []) words.set(word, (words.get(word) ?? 0) + 1);
    const visit = node => {
      if (ts.isCallExpression(node) || ts.isNewExpression(node)) {
        for (const signature of checker.getTypeAtLocation(node.expression).getCallSignatures()) {
          const target = signature.getDeclaration(), name = target && named(target);
          if (!name || name === 'constructor') continue;
          if (!found.has(target)) {
            const at = target.getSourceFile();
            found.set(target, { name, file: path.relative(root, at.fileName).replaceAll('\\', '/'), line: at.getLineAndCharacterOfPosition(target.getStart()).line + 1, callers: new Set(), loose: false });
          }
          const caller = enclosing(node), entry = found.get(target);
          if (caller) entry.callers.add(`${file}#${caller}`); else entry.loose = true;
        }
      }
      ts.forEachChild(node, visit);
    };
    visit(source);
  }
  // 3-12 callers, all of them named, so that the answer is a list that can be checked.
  return [...found.values()].filter(e => !e.loose && e.callers.size >= 3 && e.callers.size <= 12 && /^[\w$]{3,}$/.test(e.name))
    .map(e => ({ ...e, words: words.get(e.name), callers: [...e.callers].sort() }))
    .sort((a, b) => a.file < b.file ? -1 : a.file > b.file ? 1 : a.line - b.line);
};

const draw = (list, wanted) => {
  const taken = new Set();
  while (taken.size < Math.min(wanted, list.length)) taken.add(Math.floor(random() * list.length));
  return [...taken].map(i => list[i]);
};

const out = [];
for (const dir of dirs) {
  const root = path.resolve(dir), all = candidates(root);
  // Half are names a text search finds everywhere; where there are too few, rare names take their place.
  const common = all.filter(e => e.words > 100), rare = all.filter(e => e.words <= 40);
  const drawn = draw(common, Math.floor(count / 2)).map(e => ['common', e]);
  drawn.push(...draw(rare, count - drawn.length).map(e => ['rare', e]));
  console.error(`${path.basename(root)}: ${rare.length} rare and ${common.length} common names to draw from`);
  for (const [stratum, { name, file, line, words, callers }] of drawn) out.push({ repository: path.basename(root), stratum, name, file, line, words, callers });
}
console.log(JSON.stringify(out, null, 1));
