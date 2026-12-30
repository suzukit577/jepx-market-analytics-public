"""Check package boundaries and rules for adding maintenance scripts."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "src" / "jepx_market_analytics"
ALLOWED_IMPORTS = {
    "core": {"core"},
    "data": {"core", "data"},
    "warehouse": {"core", "data", "warehouse"},
    "analytics": {"core", "data", "analytics"},
    "experiments": {"core", "experiments"},
    "forecasting": {"core", "analytics", "forecasting"},
    "topology": {"core", "topology"},
    "risk": {"core", "data", "analytics", "risk"},
    "studies": {"core", "data", "analytics", "forecasting", "risk", "studies"},
    "presentation": {"presentation"},
}
# Keep audit and self-review decisions independent of the analysis package.
REPOSITORY_SCRIPTS = {
    "agent_review_stop.py",
    "audit_jepx_csv.py",
    # Check dependency exception scope and expiration in make security before judging audit results.
    "check_dependency_audit.py",
    "test_dependency_audit.py",
}


def _domain(path: Path) -> str | None:
    """Return the first directory beneath the package as the domain name."""
    relative = path.relative_to(PACKAGE)
    return relative.parts[0] if len(relative.parts) > 1 else None


def _imported_domains(path: Path) -> set[str]:
    """Collect top-level internal packages referenced by a module."""
    result: set[str] = set()
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module is not None:
            names = [node.module]
        elif isinstance(node, ast.Import):
            # Inspect fully qualified alias names so alternate import syntax cannot bypass
            # dependency checks.
            names = [alias.name for alias in node.names]
        else:
            continue
        for name in names:
            parts = name.split(".")
            if len(parts) >= 2 and parts[0] == "jepx_market_analytics":
                result.add(parts[1])
    return result


def test_domain_imports_follow_direction() -> None:
    """Reject reverse dependencies from lower-level domains to execution and analysis."""
    violations: list[str] = []
    for path in sorted(PACKAGE.rglob("*.py")):
        domain = _domain(path)
        if domain not in ALLOWED_IMPORTS:
            continue
        unexpected = _imported_domains(path) - ALLOWED_IMPORTS[domain]
        if unexpected:
            violations.append(f"{path.relative_to(ROOT)} -> {sorted(unexpected)}")
    assert not violations, "Invalid domain imports:\n" + "\n".join(violations)


def test_package_root_contains_only_entry_modules() -> None:
    """Prevent new purpose-prefixed modules at package root."""
    root_modules = {path.name for path in PACKAGE.glob("*.py")}
    assert root_modules == {"__init__.py", "__main__.py", "cli.py"}


def test_scripts_are_explicit_repository_tools() -> None:
    """Require a reviewable purpose for scripts to prevent temporary additions."""
    actual = {path.name for path in (ROOT / "scripts").glob("*.py")}
    assert actual == REPOSITORY_SCRIPTS
