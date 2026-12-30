"""Define public warehouse contracts and check report types."""

from __future__ import annotations

from dataclasses import asdict, dataclass

WAREHOUSE_CONTRACT_VERSION = 1


@dataclass(frozen=True)
class WarehouseCheck:
    """Pair expected and observed values for one warehouse check."""

    name: str
    expectation: str
    observed: int | str
    passed: bool


@dataclass(frozen=True)
class WarehouseValidationReport:
    """Collect warehouse checks used for publication decisions."""

    warehouse_contract_version: int
    passed: bool
    checks: tuple[WarehouseCheck, ...]

    def to_dict(self) -> dict[str, object]:
        """Convert to a JSON-compatible dictionary."""
        return {
            "warehouse_contract_version": self.warehouse_contract_version,
            "passed": self.passed,
            "checks": [asdict(check) for check in self.checks],
        }

    def require_passed(self) -> None:
        """Stop publication of incomplete runs and report the failed checks."""
        failures = [check.name for check in self.checks if not check.passed]
        if failures:
            joined = ", ".join(failures)
            raise ValueError(f"Market warehouse contract validation failed: {joined}.")
