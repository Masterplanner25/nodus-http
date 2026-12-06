"""#5: every optional extra (other than [dev]) installs something that is used:
either the package imports it, or it is an injected integration the README
shows the user importing and passing in (the circuit breaker). An extra never
adds a dependency that changes nothing."""
import ast
import pathlib
import re
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[1]
IMPORT_NAMES = {"nodus-circuit-breaker": "nodus_circuit_breaker"}


def _imported_top_level_modules():
    names = set()
    for path in (ROOT / "nodus_http").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
    return names


def test_every_extra_is_imported_by_the_package():
    extras = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"]["optional-dependencies"]
    imported = _imported_top_level_modules()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    unused = []
    for extra, reqs in extras.items():
        if extra == "dev":
            continue
        for req in reqs:
            dist = re.split(r"[<>=!~\[; ]", req, maxsplit=1)[0]
            module = IMPORT_NAMES.get(dist, dist.replace("-", "_"))
            injected = f"from {module} import" in readme   # the user imports it
            if module not in imported and not injected:
                unused.append(f"[{extra}] {dist}")
    # Through 0.1.0: ['[otel] opentelemetry-api', '[retry] tenacity'].
    assert unused == []
