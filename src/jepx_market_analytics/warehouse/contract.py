"""市場warehouseの公開contractと検査report型を定義する"""

from __future__ import annotations

from dataclasses import asdict, dataclass

WAREHOUSE_CONTRACT_VERSION = 1


@dataclass(frozen=True)
class WarehouseCheck:
    """1つのwarehouse契約について期待値と観測値を保持する"""

    name: str
    expectation: str
    observed: int | str
    passed: bool


@dataclass(frozen=True)
class WarehouseValidationReport:
    """公開判定に使うwarehouse契約の検査結果を保持する"""

    warehouse_contract_version: int
    passed: bool
    checks: tuple[WarehouseCheck, ...]

    def to_dict(self) -> dict[str, object]:
        """JSONへ保存できる辞書へ変換する"""
        return {
            "warehouse_contract_version": self.warehouse_contract_version,
            "passed": self.passed,
            "checks": [asdict(check) for check in self.checks],
        }

    def require_passed(self) -> None:
        """不合格項目を原因に含め、未完成runの公開を止める"""
        failures = [check.name for check in self.checks if not check.passed]
        if failures:
            joined = ", ".join(failures)
            raise ValueError(f"Market warehouse contract validation failed: {joined}.")
