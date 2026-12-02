"""Count nonblank business lines and distinguish Python docstrings and standalone comments."""

import argparse
import ast
import io
import json
import tokenize
from collections import Counter
from pathlib import Path

ROOTS = ("agent", "api", "core", "documents", "models", "utils", "web/src")
EXTENSIONS = {".py", ".ts", ".tsx", ".vue", ".css", ".scss", ".js", ".jsx"}


def python_docstring_lines(source):
    lines = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            if ast.get_docstring(node, clean=False) is not None:
                statement = node.body[0]
                lines.update(range(statement.lineno, statement.end_lineno + 1))
    return lines


def count_file(path):
    text = path.read_text(encoding="utf-8")
    is_python = path.suffix == ".py"
    docstrings = python_docstring_lines(text) if is_python else set()
    comments = set()
    if is_python:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT and not token.line[: token.start[1]].strip():
                comments.add(token.start[0])
    counts = Counter(files=1, nonblank=0, code=0, comment=0, docstring=0)
    end_marker = ""
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped:
            continue
        category = "code"
        if is_python:
            if number in docstrings:
                category = "docstring"
            elif number in comments:
                category = "comment"
        else:
            if not end_marker:
                if stripped.startswith("//"):
                    category = "comment"
                elif stripped.startswith("/*"):
                    end_marker = "*/"
                elif stripped.startswith("<!--"):
                    end_marker = "-->"
            if end_marker:
                _, found, suffix = stripped.partition(end_marker)
                category = "code" if found and suffix.strip() else "comment"
                if found:
                    end_marker = ""
        counts[category] += 1
        counts["nonblank"] += 1
    return counts


def count(checkout):
    roots = {}
    for root in ROOTS:
        counts = Counter()
        for path in sorted((checkout / root).rglob("*")):
            if path.suffix in EXTENSIONS and "local_models" not in path.parts and path.is_file():
                counts.update(count_file(path))
        roots[root] = counts
    total = Counter()
    for counts in roots.values():
        total.update(counts)
    assert total["nonblank"] == total["code"] + total["docstring"] + total["comment"]
    return {"total": total, "roots": roots}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, nargs="+")
    args = parser.parse_args()
    for checkout in args.checkout:
        print(json.dumps(count(checkout), ensure_ascii=False))
