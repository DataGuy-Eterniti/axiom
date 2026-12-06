"""Structural indexing of Python source code."""

import ast
import subprocess
import tokenize
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CodeChunk:
    chunk_id: str
    path: str
    symbol: str
    kind: str
    start_line: int
    end_line: int
    text: str


class StructuralIndexer:

    def __init__(self, max_chars=4000):
        if max_chars <= 0:
            raise ValueError("max_chars must be positive")

        self.max_chars = max_chars
        self.errors = []

    def parse_file(self, path, root):
        path = Path(path).resolve()
        root = Path(root).resolve()

        relative = path.relative_to(root).as_posix()

        if path.stat().st_size > 1_000_000:
            raise ValueError("Source file exceeds size limit")

        with tokenize.open(path) as stream:
            source = stream.read()

        tree = ast.parse(source)
        lines = source.splitlines()

        chunks = []

        def emit(symbol, kind, start, end):
            buffer = []
            part_start = start
            size = 0

            def flush(last):
                nonlocal buffer, size

                if not buffer:
                    return

                chunks.append(
                    CodeChunk(
                        chunk_id=(
                            f"{relative}:{symbol}:"
                            f"{part_start}-{last}"
                        ),
                        path=relative,
                        symbol=symbol,
                        kind=kind,
                        start_line=part_start,
                        end_line=last,
                        text="\n".join(buffer),
                    )
                )

                buffer = []
                size = 0

            for number in range(start, end + 1):
                line = lines[number - 1]

                if len(line) > self.max_chars:
                    raise ValueError(
                        "Source line exceeds chunk limit"
                    )

                if buffer and (
                    size + len(line) + 1 > self.max_chars
                ):
                    flush(number - 1)
                    part_start = number

                buffer.append(line)
                size += len(line) + 1

            flush(end)

        def visit(node, parent=""):
            for child in ast.iter_child_nodes(node):
                if isinstance(
                    child,
                    (ast.FunctionDef,
                     ast.AsyncFunctionDef,
                     ast.ClassDef),
                ):
                    symbol = (
                        f"{parent}.{child.name}"
                        if parent else child.name
                    )

                    start = min(
                        [child.lineno] +
                        [
                            d.lineno
                            for d in child.decorator_list
                        ]
                    )

                    emit(
                        symbol,
                        type(child).__name__,
                        start,
                        child.end_lineno,
                    )

                    visit(child, symbol)

                else:
                    visit(child, parent)

        visit(tree)

        if not chunks and lines:
            emit(
                "<module>",
                "module",
                1,
                len(lines),
            )

        return chunks

    def index_repository(self, repository):
        root = Path(repository).resolve()
        self.errors = []

        result = subprocess.run(
            ["git", "ls-files", "-z", "--", "*.py"],
            cwd=root,
            capture_output=True,
            check=True,
            timeout=30,
        )

        filenames = result.stdout.decode(
            "utf-8"
        ).split("\0")

        chunks = []

        for filename in filenames:
            if not filename:
                continue

            path = root / filename

            try:
                if path.is_symlink():
                    continue

                path.resolve().relative_to(root)

                if path.is_file():
                    chunks.extend(
                        self.parse_file(path, root)
                    )

            except (
                SyntaxError,
                ValueError,
                OSError,
                UnicodeError,
            ) as exc:
                self.errors.append({
                    "path": filename,
                    "error_type": type(exc).__name__,
                })

        return chunks
