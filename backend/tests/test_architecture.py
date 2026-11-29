"""ADR 0001: a module never imports another module's models, except the shared core."""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
CORE_MODULES = {"people", "identity", "church"}


def imported_models(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names = []
        if isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
        elif isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        for name in names:
            parts = name.split(".")
            if len(parts) >= 4 and parts[:2] == ["app", "modules"] and parts[3] == "models":
                found.add(parts[2])
    return found


def test_modules_only_import_their_own_or_core_models():
    violations = []
    for path in (APP / "modules").glob("*/*.py"):
        module = path.parent.name
        for other in imported_models(path) - {module} - CORE_MODULES:
            violations.append(f"{path.relative_to(APP)} importa models de {other}")
    assert violations == []


def test_every_model_is_registered_for_alembic():
    registry = (APP / "models.py").read_text(encoding="utf-8")
    for path in (APP / "modules").glob("*/models.py"):
        assert f"app.modules.{path.parent.name}.models" in registry, f"{path.parent.name} fora de app/models.py"
