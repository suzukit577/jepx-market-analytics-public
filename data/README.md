# Data handling

[日本語](../docs/ja/data/README.md) · [Documentation](../docs/README.md)

Follow each provider’s terms when downloading data. Keep original files, DuckDB databases and analysis runs out of Git. This repository includes the download and validation code, configurations that pin the inputs, and small synthetic test datasets.

Use only data whose terms permit publication of derived results under conditions such as attribution. Exclude individual transmission and distribution operators’ data from the default download until their respective terms have been checked.

## Storage

```text
data/
├── raw/                 Original downloads and retrieval records
│   ├── jepx/           Annual day-ahead and price sensitivity CSV files
│   ├── hjks/
│   ├── occto/interconnector_flow/
│   ├── fundamentals/demand/
│   ├── fundamentals/generation/
│   ├── fundamentals/weather/
│   ├── fundamentals/fuel-import/
│   └── public-archive-20261012/
│       ├── jepx/       All official annual series, daily bid curves and split areas
│       ├── occto/      Supply, demand, generation, reserve margins and grid constraints in 10 areas
│       ├── jma-observation/  Hourly observations from representative stations in 10 areas
│       └── jma-forecast/     Forecasts with issue times for representative zones in 10 areas
├── processed/           Intermediate data that can be rebuilt from the downloads
├── public-warehouse/    Core market DuckDB database and register
├── fundamentals-warehouse/  Database and register extended with demand, generation, weather and fuel
└── warehouse/           Validation database and register excluded from public results
```

In DuckDB, Bronze records the version of each download, Silver stores values checked for format and units, Reference defines directions, mappings and thresholds, and Gold holds reusable aggregates and joins. Rebuild the core analysis from `public-warehouse/` and the public fundamentals analysis from `fundamentals-warehouse/`. Neither requires restricted or irretrievable inputs from `warehouse/`. See the [warehouse design](../docs/design/medallion-architecture.md) for validation and transformations between layers and the [Gold data model](../docs/design/gold-data-model.md) for the entity–relationship diagram and logical keys.

## Handling rules

1. Keep original files intact. Store corrections as separate versions.
2. Verify SHA-256 over the complete file for a closed fiscal year and over the original bytes through `source_end` for the current fiscal year.
3. Keep delivery, retrieval, publication and assumed availability times separate.
4. Flag missing and duplicate records, deviations from the five- or 30-minute grid and unknown units. Never correct them silently.
5. Keep finite extreme prices even when they qualify as outliers.
6. Use observed values only for retrospective analysis if their historical releases cannot be verified.
7. Record the provider, dataset name, version and input hashes with each result.

## Download commands

```sh
uv run --locked jepx-market download-jepx configs/sources/jepx-20261003.toml
uv run --locked jepx-market download-price-sensitivity configs/sources/jepx-price-sensitivity-20261003.toml
uv run --locked jepx-market download-interconnector configs/sources/occto-interconnector-20261003.toml
uv run --locked jepx-market acquire-fundamentals configs/fundamentals.toml
uv run --locked jepx-market validate-public-archive configs/sources/public-data-archive-20261012.toml
uv run --locked jepx-market acquire-public-archive configs/sources/public-data-archive-20261012.toml
uv run --locked jepx-market download-hjks data/raw/hjks
```

`acquire-public-archive` fetches official inputs for price formation, day-ahead forecasting, market risk and forward market structure. To resume a long download in parts, select `jepx-annual`, `jepx-daily`, `occto`, `jma-observation` or `jma-forecast` with `--group`. If the original file and manifest already exist for a period, the command skips the network request. It will not overwrite a stored version with different bytes.

See [data sources](../docs/sources/data-sources.en.md) for providers and conditions of use, and the [run guide](../docs/guides/getting-started.md) for building DuckDB and estimating risk.
