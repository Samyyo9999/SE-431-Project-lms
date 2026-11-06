"""Static metrics for the Phase 5 quality evaluation.

Usage:  python tools/metrics.py <file-or-folder> [...]

Reports, per analysed code base:
  * LOC  - physical lines, source lines (SLOC), comment and blank lines
  * number of functions/methods and classes
  * McCabe cyclomatic complexity (CC) per function, average and maximum
  * DB dependencies - modules importing a database library, functions
    that talk to the database directly (SQL strings or connection/cursor
    calls), and how many of those lie OUTSIDE the storage layer

Cyclomatic complexity is counted the same way radon does it:
  CC = 1 + one for each if/elif, for, while, except, with-less boolean
  operator (each extra `and`/`or` operand), conditional expression,
  assert, and each `for`/`if` inside a comprehension.
"""
import ast
import json
import pathlib
import sys

DB_MODULES = {"sqlite3", "sqlalchemy"}
# Calls that only make sense on a database connection / cursor.
DB_CALLS = {"execute", "executemany", "executescript", "cursor", "commit",
            "rollback", "fetchone", "fetchall", "connect"}


def cyclomatic_complexity(func):
    cc = 1
    for node in _own_nodes(func):   # nested definitions are measured alone
        if isinstance(node, (ast.If, ast.For, ast.While, ast.AsyncFor,
                             ast.IfExp, ast.Assert, ast.ExceptHandler)):
            cc += 1
        elif isinstance(node, ast.BoolOp):
            cc += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            cc += 1 + len(node.ifs)
    return cc


def _own_nodes(func):
    """Nodes of a function body, excluding nested functions/classes."""
    stack = list(func.body)
    while stack:
        node = stack.pop()
        yield node
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef,
                                      ast.ClassDef)):
                stack.append(child)


def touches_db(func):
    for node in _own_nodes(func):
        if isinstance(node, ast.Call):
            target = node.func
            name = target.attr if isinstance(target, ast.Attribute) else (
                target.id if isinstance(target, ast.Name) else "")
            if name in DB_CALLS:
                return True
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value.upper()
            if any(k in text for k in ("SELECT ", "INSERT ", "UPDATE ",
                                       "CREATE TABLE")):
                return True
    return False


def count_sql(func):
    keys = ("SELECT ", "INSERT ", "UPDATE ", "DELETE ", "CREATE TABLE")
    return sum(1 for n in _own_nodes(func)
               if isinstance(n, ast.Constant) and isinstance(n.value, str)
               and any(k in n.value.upper() for k in keys))


def line_counts(source):
    physical = source.count("\n") + (0 if source.endswith("\n") else 1)
    blank = comment = 0
    for line in source.splitlines():
        stripped = line.strip()
        if not stripped:
            blank += 1
        elif stripped.startswith("#"):
            comment += 1
    return physical, physical - blank - comment, comment, blank


def analyse_file(path):
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    physical, sloc, comment, blank = line_counts(source)
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    functions, classes = [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            classes.append(node.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append({
                "name": node.name,
                "line": node.lineno,
                "cc": cyclomatic_complexity(node),
                "loc": node.end_lineno - node.lineno + 1,
                "db": touches_db(node),
                "sql": count_sql(node),
            })
    return {
        "file": str(path), "loc": physical, "sloc": sloc,
        "comments": comment, "blank": blank,
        "classes": classes, "functions": functions,
        "db_imports": sorted(imports & DB_MODULES),
    }


def analyse(paths):
    files = []
    for p in map(pathlib.Path, paths):
        targets = sorted(p.rglob("*.py")) if p.is_dir() else [p]
        files += [analyse_file(t) for t in targets
                  if t.name != "__init__.py" or t.stat().st_size]
    funcs = [f for fi in files for f in fi["functions"]]
    ccs = [f["cc"] for f in funcs] or [0]
    return {
        "files": files,
        "summary": {
            "modules": len(files),
            "loc": sum(f["loc"] for f in files),
            "sloc": sum(f["sloc"] for f in files),
            "functions": len(funcs),
            "classes": sum(len(f["classes"]) for f in files),
            "cc_total": sum(ccs),
            "cc_average": round(sum(ccs) / len(ccs), 2),
            "cc_max": max(ccs),
            "cc_max_function": max(funcs, key=lambda f: f["cc"])["name"]
            if funcs else None,
            "modules_importing_db": sum(1 for f in files if f["db_imports"]),
            "functions_with_direct_db_access":
                sum(1 for f in funcs if f["db"]),
            "db_access_outside_storage_layer":
                sum(1 for fi in files if "storage" not in fi["file"]
                    for f in fi["functions"] if f["db"]),
            "embedded_sql_statements": sum(f["sql"] for f in funcs),
            "sql_outside_storage_layer":
                sum(f["sql"] for fi in files if "storage" not in fi["file"]
                    for f in fi["functions"]),
        },
    }


def print_report(result):
    for fi in result["files"]:
        print(f"\n{fi['file']}  LOC={fi['loc']} SLOC={fi['sloc']} "
              f"classes={len(fi['classes'])} db_imports={fi['db_imports']}")
        for f in fi["functions"]:
            print(f"   {f['name']:<28} line {f['line']:<4} LOC {f['loc']:<4}"
                  f" CC {f['cc']:<3} {'DB' if f['db'] else ''}"
                  f"{' SQL=' + str(f['sql']) if f['sql'] else ''}")
    print("\nSUMMARY")
    for key, value in result["summary"].items():
        print(f"   {key:<34} {value}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--json"]
    report = analyse(args)
    if "--json" in sys.argv:
        print(json.dumps(report, indent=2))
    else:
        print_report(report)
