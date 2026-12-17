"""ファンダメンタルズRaw版を検査し、Bronzeへ来歴を登録する"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import duckdb


def _manifest(path: Path) -> dict[str, object]:
    """Raw取得記録と元fileのhashを照合し、改変された入力を拒否する"""
    manifest_path = path.with_suffix(path.suffix + ".download.json")
    try:
        value: object = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read acquisition manifest for {path.name}.") from exc
    if not isinstance(value, dict):
        raise ValueError(f"Acquisition manifest for {path.name} must be an object.")
    # manifestだけの改変では入力版を偽装できないよう、Raw本体からhashを再計算する
    payload = path.read_bytes()
    if value.get("sha256") != hashlib.sha256(payload).hexdigest():
        raise ValueError(f"Raw file {path.name} differs from its acquisition manifest.")
    return value


def _required_text(manifest: dict[str, object], name: str, path: Path) -> str:
    """取得記録の必須文字列を空でない値として返す"""
    value = manifest.get(name)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Acquisition manifest for {path.name} has invalid {name}.")
    return value


def _required_int(manifest: dict[str, object], name: str, path: Path) -> int:
    """取得記録の必須整数を非負の値として返す"""
    value = manifest.get(name)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"Acquisition manifest for {path.name} has invalid {name}.")
    return value


def _downloaded_at(manifest: dict[str, object], path: Path) -> datetime:
    """取得時刻をUTC offset付きのdatetimeとして返す"""
    try:
        value = datetime.fromisoformat(_required_text(manifest, "downloaded_at", path))
    except ValueError as exc:
        raise ValueError(f"Acquisition manifest for {path.name} has invalid time.") from exc
    if value.utcoffset() is None:
        raise ValueError(f"Acquisition time for {path.name} has no UTC offset.")
    return value


def _snapshot_id(manifest: dict[str, object], path: Path) -> str:
    """provider、dataset、hashから衝突しにくい入力版IDを作る"""
    provider = _required_text(manifest, "provider", path).lower()
    dataset = _required_text(manifest, "dataset", path).lower()
    digest = _required_text(manifest, "sha256", path)
    # 人が追える接頭辞と内容hashを組み合わせ、ファイル名変更から版IDを独立させる
    return f"{provider}-{dataset}-{digest[:16]}"


def _insert_snapshot(
    connection: duckdb.DuckDBPyConnection,
    path: Path,
    manifest: dict[str, object],
    row_count: int,
) -> str:
    """既存Bronze契約へファンダメンタルズの入力版を1件登録する"""
    snapshot_id = _snapshot_id(manifest, path)
    period_start = _required_text(manifest, "period_start", path)
    query = """
        INSERT INTO bronze.source_snapshot (
            snapshot_id
            , provider
            , dataset
            , period_label
            , fiscal_year
            , filename
            , sha256
            , byte_count
            , row_count
            , source_url
            , release_timestamp_status
            , downloaded_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ;
    """
    connection.execute(
        query,
        (
            snapshot_id,
            _required_text(manifest, "provider", path),
            _required_text(manifest, "dataset", path),
            f"{period_start}/{_required_text(manifest, 'period_end', path)}",
            int(period_start[:4]),
            path.name,
            _required_text(manifest, "sha256", path),
            _required_int(manifest, "byte_count", path),
            row_count,
            _required_text(manifest, "source_url", path),
            # 提供元の公開時刻が得られない入力では、取得時刻を公開時刻として代用しない
            "download_time_only",
            _downloaded_at(manifest, path),
        ),
    )
    return snapshot_id
