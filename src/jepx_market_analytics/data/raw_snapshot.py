"""取得した公開データの元バイト列と来歴を変更せずに保存する"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections.abc import Mapping
from datetime import UTC, date, datetime
from pathlib import Path

from jepx_market_analytics.core.artifacts import sha256_file
from jepx_market_analytics.data.contracts import DataError


def snapshot_manifest_path(path: Path) -> Path:
    """Rawファイルに対応する取得記録のパスを返す"""
    return path.with_suffix(path.suffix + ".download.json")


def raw_snapshot_exists(
    path: Path,
    *,
    expected_metadata: Mapping[str, object] | None = None,
) -> bool:
    """元バイト列と取得記録がそろい、記録したhashと一致する場合だけ取得済みとみなす"""
    manifest = snapshot_manifest_path(path)
    if not path.is_file() or not manifest.is_file():
        return False
    digest = sha256_file(path)
    metadata = _load_manifest(manifest)
    if metadata.get("sha256") != digest or metadata.get("byte_count") != path.stat().st_size:
        raise DataError(f"Raw snapshot manifest does not match bytes: {path.name}.")
    if expected_metadata is not None and any(
        metadata.get(key) != value for key, value in expected_metadata.items()
    ):
        raise DataError(f"Raw snapshot manifest does not match requested scope: {path.name}.")
    return True


def _load_manifest(path: Path) -> dict[str, object]:
    """取得記録をobjectとして読み、壊れたJSONや非objectを拒否する"""
    try:
        value: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DataError(f"Raw snapshot manifest cannot be parsed: {path.name}.") from exc
    if not isinstance(value, dict):
        raise DataError(f"Raw snapshot manifest must be an object: {path.name}.")
    return value


def _verify_manifest(path: Path, digest: str, byte_count: int) -> None:
    """取得記録のhashとbyte数が保存対象に一致することを確認する"""
    metadata = _load_manifest(path)
    if metadata.get("sha256") != digest or metadata.get("byte_count") != byte_count:
        raise DataError(f"Raw snapshot manifest conflicts with bytes: {path.name}.")


def write_exclusive_bytes(path: Path, payload: bytes) -> None:
    """同じdirectoryの完了済み一時fileをhard linkし、既存fileを上書きせず公開する"""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{path.name}.",
            dir=path.parent,
            delete=False,
        ) as output:
            temporary_path = Path(output.name)
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        # hard linkは既存targetを置換せず、完了したinodeだけを最終名へ公開する
        os.link(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def write_exclusive_json(path: Path, value: object) -> None:
    """非有限数を拒否したJSONを原子的かつ排他的に保存する"""

    def json_default(item: object) -> str:
        """取得記録の日付と時刻だけをISO文字列へ変換する"""
        if isinstance(item, date):
            return item.isoformat()
        raise TypeError(f"Unsupported JSON value: {type(item).__name__}")

    payload = (
        json.dumps(
            value,
            ensure_ascii=False,
            default=json_default,
            allow_nan=False,
            indent=2,
        )
        + "\n"
    ).encode("utf-8")
    write_exclusive_bytes(path, payload)


def save_raw_snapshot(
    path: Path,
    payload: bytes,
    *,
    metadata: Mapping[str, object],
    downloaded_at: datetime | None = None,
) -> None:
    """検査済みの元バイト列を排他的に作成し、SHA-256付き取得記録を保存する"""
    if not payload:
        raise DataError("Raw snapshot payload must not be empty.")
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(payload).hexdigest()
    manifest = snapshot_manifest_path(path)
    if path.exists():
        existing_digest = sha256_file(path)
        if existing_digest != digest:
            raise DataError(f"Raw snapshot already exists with different bytes: {path.name}.")
        if manifest.exists():
            _verify_manifest(manifest, digest, len(payload))
    else:
        if manifest.exists():
            _verify_manifest(manifest, digest, len(payload))
        write_exclusive_bytes(path, payload)
    if manifest.exists():
        return
    write_exclusive_json(
        manifest,
        {
            **metadata,
            "filename": path.name,
            "downloaded_at": downloaded_at or datetime.now(UTC),
            "sha256": digest,
            "byte_count": len(payload),
        },
    )
