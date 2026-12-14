"""Optional zero-dependency import adapters (CSV exports)."""

from integrations.optional.csv_import import (
    DATASET_SCHEMAS,
    CSVImportResult,
    import_csv_dataset,
)

__all__ = ["DATASET_SCHEMAS", "CSVImportResult", "import_csv_dataset"]
