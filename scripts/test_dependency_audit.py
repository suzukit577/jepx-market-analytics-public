"""一時的な警告の対象と失効条件を検証する"""

import unittest
from contextlib import redirect_stdout
from datetime import date
from io import StringIO

from check_dependency_audit import check_audit

LAST_DAY = date(2027, 1, 31)
PILLOW = {
    "name": "pillow",
    "version": "13.0.0",
    "vulns": [{"id": "CVE-2026-137940", "fix_versions": []}],
}
LIGHTGBM = {
    "name": "lightgbm",
    "version": "4.7.0",
    "vulns": [{"id": "CVE-2026-92786", "fix_versions": []}],
}
EDITABLE = {
    "name": "jepx-market-analytics",
    "skip_reason": "distribution marked as editable",
}


class DependencyAuditTest(unittest.TestCase):
    """実際の監査と同じ形式の入力で終了判定とログを確認する"""

    def test_warning_expires_after_january_31(self) -> None:
        """期限当日は警告を出し、翌日は同じ指摘で失敗する"""
        report = {"dependencies": [EDITABLE, PILLOW, LIGHTGBM]}
        with redirect_stdout(StringIO()) as log:
            self.assertTrue(check_audit(report, 1, LAST_DAY))
            self.assertIn("::warning::pillow 13.0.0 CVE-2026-137940", log.getvalue())
            self.assertIn("::warning::lightgbm 4.7.0 CVE-2026-92786", log.getvalue())
            self.assertFalse(check_audit(report, 1, date(2027, 2, 1)))

    def test_fix_or_other_finding_blocks_the_audit(self) -> None:
        """修正版の検出、別のパッケージやバージョン、別の指摘で失敗する"""
        for package in (PILLOW, LIGHTGBM):
            finding = package["vulns"][0]
            for change in (
                {"vulns": [{**finding, "fix_versions": ["99.0.0"]}]},
                {"name": "another-package"},
                {"version": "0.0.1"},
                {"vulns": [finding, {"id": "another-id", "fix_versions": []}]},
            ):
                report = {"dependencies": [{**package, **change}]}
                with self.subTest(change=change), redirect_stdout(StringIO()):
                    self.assertFalse(check_audit(report, 1, LAST_DAY))

    def test_incomplete_audit_and_inconsistent_exit_status_fail(self) -> None:
        """結果が空の場合や監査漏れ、終了コードの不一致を拒否する"""
        clean = {**PILLOW, "vulns": []}
        self.assertTrue(check_audit({"dependencies": [clean]}, 0, LAST_DAY))
        for dependencies, status in (
            ([], 0),
            ([clean, {"name": "other", "skip_reason": "not found"}], 0),
            ([EDITABLE], 0),
            ([clean, {**EDITABLE, "skip_reason": "not found"}], 0),
            ([clean], 1),
            ([PILLOW], 0),
            ([PILLOW], 2),
            ([{**PILLOW, "vulns": [{"id": "CVE-2026-137940", "fix_versions": None}]}], 1),
        ):
            with self.subTest(dependencies=dependencies, status=status):
                with redirect_stdout(StringIO()), self.assertRaises(ValueError):
                    check_audit({"dependencies": dependencies}, status, LAST_DAY)


if __name__ == "__main__":
    unittest.main()
