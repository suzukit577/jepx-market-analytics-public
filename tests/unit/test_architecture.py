"""パッケージ境界と保守用スクリプトの追加規則を検査する"""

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
# 監査と自己レビューの継続判断は分析パッケージから独立させる
REPOSITORY_SCRIPTS = {
    "agent_review_stop.py",
    "audit_jepx_csv.py",
    # make security で依存監査の期限と例外の範囲を検証してから実際の監査結果を判定する
    "check_dependency_audit.py",
    "test_dependency_audit.py",
}


def _domain(path: Path) -> str | None:
    """パッケージ直下の最初のディレクトリを領域名として返す"""
    relative = path.relative_to(PACKAGE)
    return relative.parts[0] if len(relative.parts) > 1 else None


def _imported_domains(path: Path) -> set[str]:
    """1つのモジュールが参照する内部パッケージの第1階層を集める"""
    result: set[str] = set()
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module is not None:
            names = [node.module]
        elif isinstance(node, ast.Import):
            # import形式を変えるだけで依存検査を回避できないよう、aliasの完全名も調べる
            names = [alias.name for alias in node.names]
        else:
            continue
        for name in names:
            parts = name.split(".")
            if len(parts) >= 2 and parts[0] == "jepx_market_analytics":
                result.add(parts[1])
    return result


def test_domain_imports_follow_direction() -> None:
    """下位domainから実行・分析domainへの逆依存を拒否する"""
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
    """用途を接頭辞で表したモジュールがパッケージ直下へ増えることを防ぐ"""
    root_modules = {path.name for path in PACKAGE.glob("*.py")}
    assert root_modules == {"__init__.py", "__main__.py", "cli.py"}


def test_scripts_are_explicit_repository_tools() -> None:
    """用途不明の一時処理をscriptsへ追加させず、追加理由を確認できるようにする"""
    actual = {path.name for path in (ROOT / "scripts").glob("*.py")}
    assert actual == REPOSITORY_SCRIPTS
