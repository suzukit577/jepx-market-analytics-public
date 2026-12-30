"""Allow inspection through the official DuckDB UI without changing the public database."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import duckdb

from jepx_market_analytics.warehouse.publisher import load_market_catalog

logger = logging.getLogger(__name__)


def _sql_string_literal(value: str) -> str:
    """Quote ATTACH paths as SQL literals where binding is unavailable."""
    if "\x00" in value:
        raise ValueError("Database path must not contain a NUL character.")
    return "'" + value.replace("'", "''") + "'"


def attach_market_read_only(
    connection: duckdb.DuckDBPyConnection,
    database: Path,
) -> None:
    """Attach an existing DuckDB as the read-only market catalog."""
    resolved = database.resolve(strict=True)
    database_sql_literal = _sql_string_literal(str(resolved))
    # DuckDB ATTACH cannot bind filenames. Interpolate only quoted literals.
    query_attach = f"ATTACH {database_sql_literal} AS market (READ_ONLY);"
    query_verify = """
        SELECT
            count(*)
        FROM
            information_schema.tables
        WHERE
            table_catalog = 'market'
            AND table_schema IN ('bronze', 'silver', 'gold')
        ;
    """
    connection.execute(query_attach)
    result = connection.execute(query_verify).fetchone()
    if result is None or int(result[0]) == 0:
        raise ValueError("Attached market database has no medallion relations.")


def start_market_preview(warehouse_dir: Path, ui_catalog: Path) -> None:
    """Launch and keep the UI running from a separate writable catalog."""
    catalog = load_market_catalog(warehouse_dir)
    ui_catalog.parent.mkdir(parents=True, exist_ok=True)
    if ui_catalog.resolve() == catalog.database.resolve():
        raise ValueError("UI catalog must be separate from the market database.")

    query_install = "INSTALL ui;"
    query_load = "LOAD ui;"
    query_start = "CALL start_ui();"
    query_stop = "CALL stop_ui_server();"
    with duckdb.connect(str(ui_catalog)) as connection:
        attach_market_read_only(connection, catalog.database)
        # First launch contacts the official distribution site for the UI extension.
        connection.execute(query_install)
        connection.execute(query_load)
        connection.execute(query_start)
        logger.info("Started DuckDB UI: http://localhost:4213")
        logger.info("Select market under Databases on the left. Press Ctrl-C to stop.")
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            logger.info("Stopping DuckDB UI.")
        finally:
            connection.execute(query_stop)
