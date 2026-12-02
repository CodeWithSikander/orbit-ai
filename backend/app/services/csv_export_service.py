"""Streaming CSV response helpers with spreadsheet formula-injection protection."""

import csv
from io import StringIO
from typing import Any, Callable, Sequence

from fastapi.responses import StreamingResponse

CSV_PAGE_SIZE = 500


def safe_csv_cell(value: Any) -> Any:
    """Prefix dangerous text cells so spreadsheet software treats them as text."""
    if isinstance(value, str):
        if value.startswith(("\t", "\r", "\n")) or value.lstrip(
            " \t\r\n"
        ).startswith(("=", "+", "-", "@")):
            return "'" + value
    return value


def stream_csv_response(
    *,
    filename: str,
    columns: Sequence[str],
    fetch_page: Callable[[int, int], tuple[list[Any], int]],
    serialize_row: Callable[[Any], Sequence[Any]],
) -> StreamingResponse:
    """Stream CSV headers and bounded database pages without building one large file."""

    def generate():
        buffer = StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\r\n")
        writer.writerow(columns)
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)

        skip = 0
        while True:
            items, total = fetch_page(skip, CSV_PAGE_SIZE)
            if not items:
                break
            for item in items:
                writer.writerow(safe_csv_cell(value) for value in serialize_row(item))
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)
            skip += len(items)
            if skip >= total:
                break
        buffer.close()

    return StreamingResponse(
        generate(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
