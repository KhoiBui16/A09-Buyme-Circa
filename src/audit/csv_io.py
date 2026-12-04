"""Parse order CSV files and preserve physical line numbers."""

import csv
from pathlib import Path
from typing import TextIO

from src.audit.clean import SOURCE_COLUMNS, CsvOrder


def read_orders_csv(source: TextIO) -> list[CsvOrder]:
    """Read the five CSV fields and number each record from its original line."""
    reader = csv.reader(source, strict=True)
    header = next(reader, [])
    if len(header) != len(SOURCE_COLUMNS) or set(header) != set(SOURCE_COLUMNS):
        raise ValueError("CSV cần đúng 5 cột: " + ", ".join(SOURCE_COLUMNS))
    orders: list[CsvOrder] = []
    while True:
        row = reader.line_num + 1
        values = next(reader, None)
        if values is None:
            return orders
        if len(values) != len(header):
            raise ValueError(f"Dòng {row}: cần đúng {len(header)} cột.")
        orders.append(CsvOrder(row=row, **dict(zip(header, values))))


def load_orders_csv(path: Path) -> list[CsvOrder]:
    """Read a UTF-8 CSV file with or without a byte order mark."""
    with path.open(encoding="utf-8-sig", newline="") as source:
        return read_orders_csv(source)
