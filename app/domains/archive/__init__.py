"""Archive domain."""

__all__ = [
    "get_archive_records",
    "import_from_excel",
    "records_to_excel",
    "save_archive_record",
]


def __getattr__(name):
    if name in __all__:
        from .archive_service import (
            get_archive_records,
            import_from_excel,
            records_to_excel,
            save_archive_record,
        )

        exports = {
            "get_archive_records": get_archive_records,
            "import_from_excel": import_from_excel,
            "records_to_excel": records_to_excel,
            "save_archive_record": save_archive_record,
        }
        return exports[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

