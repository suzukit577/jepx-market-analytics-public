"""Convert known structured artifacts in a run to index records."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from jepx_market_analytics.experiments.contracts import (
    ArtifactRecord,
    MetricRecord,
    ParameterRecord,
)
from jepx_market_analytics.experiments.documents import (
    Document,
    load_json_document,
    load_toml_document,
    parameter_records,
)
from jepx_market_analytics.experiments.metric_parsing import (
    csv_metric_records,
    summary_metric_records,
)


def load_search_documents(
    run_id: str,
    run_directory: Path,
    artifacts: Sequence[ArtifactRecord],
    defects: list[str],
) -> tuple[
    tuple[Document, ...],
    tuple[Document, ...],
    Document | None,
    tuple[ParameterRecord, ...],
    tuple[MetricRecord, ...],
]:
    """Parse known formats only and register other files as artifacts."""
    configs: list[tuple[str, Document]] = []
    summaries: list[tuple[str, Document]] = []
    environment: Document | None = None
    parameters: list[ParameterRecord] = []
    metrics: list[MetricRecord] = []
    for artifact in artifacts:
        path = run_directory / artifact.relative_path
        try:
            if artifact.format_name == "toml":
                document = load_toml_document(path)
                configs.append((artifact.relative_path, document))
                parameters.extend(parameter_records(run_id, artifact.relative_path, document))
            elif artifact.relative_path == "environment.json":
                environment = load_json_document(path)
                # Exclude individual file hashes from search parameters because source_digest
                # combines them.
                searchable_environment = {
                    key: value
                    for key, value in environment.items()
                    if key != "package_source_sha256"
                }
                parameters.extend(
                    parameter_records(run_id, artifact.relative_path, searchable_environment)
                )
            elif artifact.relative_path.endswith("summary.json"):
                document = load_json_document(path)
                summaries.append((artifact.relative_path, document))
                metrics.extend(summary_metric_records(run_id, artifact.relative_path, document))
            elif artifact.format_name == "csv" and "metric" in Path(artifact.relative_path).stem:
                metrics.extend(csv_metric_records(run_id, artifact.relative_path, path))
        except (OSError, UnicodeError, ValueError) as exc:
            defects.append(f"{artifact.relative_path} could not be parsed: {type(exc).__name__}")
    # Read the main configuration first so its seed and evaluation dates take precedence.
    configs.sort(key=lambda item: (item[0] != "config.toml", item[0]))
    summaries.sort(key=lambda item: item[0])
    return (
        tuple(document for _, document in configs),
        tuple(document for _, document in summaries),
        environment,
        tuple(parameters),
        tuple(metrics),
    )
