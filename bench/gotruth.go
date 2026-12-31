// Prints what every call in a Go repository runs, according to go/types: one JSON line per call.
// go run bench/gotruth.go <repository>
// It needs the repository's dependencies, which `go list` downloads and compiles. It runs nothing from it.
package main

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"go/ast"
	"go/importer"
	"go/parser"
	"go/token"
	"go/types"
	"io"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

type pkg struct {
	Dir, ImportPath, Export, ForTest string
	GoFiles, CgoFiles                []string
	ImportMap                        map[string]string
	DepOnly, Standard                bool
}

type call struct {
	File  string `json:"file"`
	Start int    `json:"start"`
	End   int    `json:"end"`
	// function, interface, variable, or outside: another module, the standard library.
	Kind   string `json:"kind"`
	Name   string `json:"name"`
	Target string `json:"target,omitempty"`
	Line   int    `json:"line,omitempty"`
}

func main() {
	root, err := filepath.Abs(os.Args[1])
	check(err)
	root, err = filepath.EvalSymlinks(root)
	check(err)
	out := bufio.NewWriter(os.Stdout)
	defer out.Flush()
	seen := map[string]bool{}
	check(filepath.WalkDir(root, func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() && (d.Name() == "testdata" || d.Name() == "vendor" || strings.HasPrefix(d.Name(), ".") && path != root) {
			return filepath.SkipDir
		}
		if d.Name() == "go.mod" {
			module(root, filepath.Dir(path), out, seen)
		}
		return nil
	}))
}

func check(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func module(root, dir string, out io.Writer, seen map[string]bool) {
	cmd := exec.Command("go", "list", "-e", "-test", "-deps", "-export", "-json=Dir,ImportPath,Export,ForTest,GoFiles,CgoFiles,ImportMap,DepOnly,Standard", "./...")
	cmd.Dir = dir
	pipe, err := cmd.StdoutPipe()
	check(err)
	check(cmd.Start())
	exports, own := map[string]string{}, []pkg{}
	for d := json.NewDecoder(pipe); ; {
		var p pkg
		if err := d.Decode(&p); errors.Is(err, io.EOF) {
			break
		} else {
			check(err)
		}
		exports[p.ImportPath] = p.Export
		if !p.DepOnly && !p.Standard && !strings.HasSuffix(p.ImportPath, ".test") {
			own = append(own, p)
		}
	}
	if err := cmd.Wait(); err != nil {
		fmt.Fprintln(os.Stderr, "go list:", dir, err)
	}
	// Each package is checked on its own, a few at a time.
	found, turn := make([]chan []call, len(own)), make(chan bool, 8)
	for i, p := range own {
		found[i] = make(chan []call, 1)
		go func() {
			turn <- true
			found[i] <- files(root, p, exports)
			<-turn
		}()
	}
	encode := json.NewEncoder(out)
	for _, calls := range found {
		for _, c := range <-calls {
			// Test variants of a package contain its files again.
			key := fmt.Sprint(c.File, c.Start, " ", c.End)
			if !seen[key] {
				seen[key] = true
				check(encode.Encode(c))
			}
		}
	}
}

func files(root string, p pkg, exports map[string]string) (calls []call) {
	fset := token.NewFileSet()
	var parsed []*ast.File
	for _, name := range p.GoFiles {
		if !filepath.IsAbs(name) {
			name = filepath.Join(p.Dir, name)
		}
		if f, err := parser.ParseFile(fset, name, nil, parser.SkipObjectResolution); err == nil {
			parsed = append(parsed, f)
		}
	}
	imports := importer.ForCompiler(fset, "gc", func(path string) (io.ReadCloser, error) {
		if to := p.ImportMap[path]; to != "" {
			path = to
		}
		if exports[path] == "" {
			return nil, fmt.Errorf("no export data for %s", path)
		}
		return os.Open(exports[path])
	})
	info := &types.Info{Types: map[ast.Expr]types.TypeAndValue{}, Uses: map[*ast.Ident]types.Object{}, Selections: map[*ast.SelectorExpr]*types.Selection{}, Instances: map[*ast.Ident]types.Instance{}}
	conf := types.Config{Importer: imports, Error: func(error) {}, FakeImportC: true}
	conf.Check(p.ImportPath, fset, parsed, info)
	for _, f := range parsed {
		ast.Inspect(f, func(n ast.Node) bool {
			c, ok := n.(*ast.CallExpr)
			if !ok {
				return true
			}
			start, end := fset.PositionFor(c.Pos(), false), fset.PositionFor(c.End(), false)
			file, inside := below(root, start.Filename)
			if !inside {
				return true
			}
			one, ok := target(root, fset, info, c.Fun)
			if !ok {
				return true
			}
			one.File, one.Start, one.End = file, start.Offset, end.Offset
			calls = append(calls, one)
			return true
		})
	}
	return calls
}

func below(root, path string) (string, bool) {
	rel, err := filepath.Rel(root, path)
	return filepath.ToSlash(rel), err == nil && !strings.HasPrefix(rel, "..")
}

func target(root string, fset *token.FileSet, info *types.Info, fun ast.Expr) (call, bool) {
	for {
		switch f := fun.(type) {
		case *ast.ParenExpr:
			fun = f.X
			continue
		case *ast.IndexExpr:
			if _, generic := info.Types[f.X].Type.(*types.Signature); generic {
				fun = f.X
				continue
			}
		case *ast.IndexListExpr:
			fun = f.X
			continue
		}
		break
	}
	if t, ok := info.Types[fun]; ok && (t.IsType() || t.IsBuiltin()) {
		return call{}, false
	}
	var object types.Object
	switch f := fun.(type) {
	case *ast.Ident:
		object = info.Uses[f]
	case *ast.SelectorExpr:
		object = info.Uses[f.Sel]
	case *ast.FuncLit:
		return call{}, false
	default:
		return call{Kind: "variable"}, true
	}
	switch o := object.(type) {
	case nil:
		return call{}, false
	case *types.TypeName, *types.Builtin:
		return call{}, false
	case *types.Func:
		o = o.Origin()
		one := call{Kind: "function", Name: o.Name()}
		at := fset.PositionFor(o.Pos(), false)
		file, inside := below(root, at.Filename)
		if !at.IsValid() || !inside {
			one.Kind = "outside"
			return one, true
		}
		if r := o.Type().(*types.Signature).Recv(); r != nil && types.IsInterface(r.Type()) {
			one.Kind = "interface"
		}
		one.Target, one.Line = file, at.Line
		return one, true
	default:
		return call{Kind: "variable", Name: object.Name()}, true
	}
}
