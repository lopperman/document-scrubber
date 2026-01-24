"""Extract table data from Office documents for sensitive column detection."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
import zipfile

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet
from openpyxl.worksheet.table import Table

from ..table_detector import is_sensitive_header, TableInfo


def _is_valid_scrub_value(value: str) -> bool:
    """Check if a value from a table cell should be scrubbed.

    Filters out empty, placeholder, short, and numeric values.

    Args:
        value: Cell value to check.

    Returns:
        True if the value should be added to scrub list.
    """
    if not value:
        return False

    value_lower = value.lower()

    # Skip placeholder values
    if value_lower in ("none", "null", "n/a", "-", "yes", "no", "true", "false", "tbd", "na"):
        return False

    # Skip very short values (likely not sensitive)
    if len(value) <= 2:
        return False

    # Skip pure numeric values (integers, decimals)
    cleaned = value.replace(".", "").replace("-", "").replace(",", "").replace(" ", "")
    if cleaned.isdigit():
        return False

    # Skip date-like values (MM/DD/YYYY patterns)
    if "/" in value and len(value) <= 10:
        parts = value.split("/")
        if len(parts) >= 2 and all(p.isdigit() for p in parts):
            return False

    return True


def extract_document_properties(file_path: Path) -> list[str]:
    """Extract sensitive values from Office document properties (metadata).

    Extracts creator, last modified by, company, manager, etc.

    Args:
        file_path: Path to Office document (.docx, .xlsx, .pptx).

    Returns:
        List of values found in document properties.
    """
    values: list[str] = []

    try:
        with zipfile.ZipFile(file_path, 'r') as zf:
            # Check for core.xml (creator, lastModifiedBy, etc.)
            if 'docProps/core.xml' in zf.namelist():
                content = zf.read('docProps/core.xml').decode('utf-8', errors='replace')
                # Extract values from common metadata fields
                # Creator
                for tag in ['dc:creator', 'cp:lastModifiedBy']:
                    import re
                    pattern = rf'<{tag}>([^<]+)</{tag}>'
                    matches = re.findall(pattern, content)
                    values.extend(matches)

            # Check for app.xml (company, manager, etc.)
            if 'docProps/app.xml' in zf.namelist():
                content = zf.read('docProps/app.xml').decode('utf-8', errors='replace')
                for tag in ['Company', 'Manager']:
                    import re
                    pattern = rf'<{tag}>([^<]+)</{tag}>'
                    matches = re.findall(pattern, content)
                    values.extend(matches)

    except Exception:
        pass

    # Filter empty values and return unique
    return list(set(v.strip() for v in values if v and v.strip()))


def extract_excel_sensitive_values(file_path: Path) -> list[str]:
    """Extract values from sensitive columns in an Excel workbook.

    Detects tables (ListObjects) and regular data ranges with header rows,
    then extracts all values from columns with sensitive headers.

    Args:
        file_path: Path to the Excel file.

    Returns:
        List of values to scrub (from sensitive columns).
    """
    values_to_scrub: list[str] = []

    try:
        wb = load_workbook(file_path, read_only=True, data_only=True)

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]

            # Extract from defined tables (ListObjects)
            if hasattr(ws, 'tables'):
                for table_name, table in ws.tables.items():
                    values = _extract_from_table(ws, table)
                    values_to_scrub.extend(values)

            # Also scan for header-like rows and extract from those
            values = _extract_from_header_rows(ws)
            values_to_scrub.extend(values)

        wb.close()

    except Exception:
        # If openpyxl fails, return empty list - XML scrubbing will still work
        pass

    # Remove duplicates and empty values
    values_to_scrub = list(set(v for v in values_to_scrub if v and str(v).strip()))

    return values_to_scrub


def _extract_from_table(ws: Worksheet, table: Table) -> list[str]:
    """Extract values from sensitive columns in a defined table.

    Args:
        ws: Worksheet containing the table.
        table: Table object.

    Returns:
        List of values from sensitive columns.
    """
    values: list[str] = []

    try:
        # Parse table reference (e.g., "A1:D10")
        table_range = table.ref
        if not table_range:
            return values

        # Get the table data
        table_data = list(ws[table_range])
        if not table_data:
            return values

        # First row is headers
        header_row = table_data[0]
        headers = [str(cell.value) if cell.value else "" for cell in header_row]

        # Find sensitive columns
        sensitive_cols: list[int] = []
        for i, header in enumerate(headers):
            if is_sensitive_header(header):
                sensitive_cols.append(i)

        # Extract values from sensitive columns
        for row in table_data[1:]:  # Skip header row
            for col_idx in sensitive_cols:
                if col_idx < len(row):
                    cell_value = row[col_idx].value
                    if cell_value is not None:
                        str_value = str(cell_value).strip()
                        if _is_valid_scrub_value(str_value):
                            values.append(str_value)

    except Exception:
        pass

    return values


def _extract_from_header_rows(ws: Worksheet) -> list[str]:
    """Scan worksheet for rows that look like headers and extract sensitive column data.

    Args:
        ws: Worksheet to scan.

    Returns:
        List of values from sensitive columns.
    """
    values: list[str] = []

    try:
        # Scan first 20 rows looking for potential header rows
        max_scan_rows = 20
        rows = list(ws.iter_rows(max_row=max_scan_rows, values_only=True))

        for row_idx, row in enumerate(rows):
            if not row:
                continue

            # Check if this row looks like a header row
            # (multiple non-empty text cells, potentially with sensitive header names)
            non_empty = [str(c) for c in row if c is not None]
            if len(non_empty) < 2:
                continue

            # Check for sensitive headers in this row
            sensitive_cols: list[int] = []
            headers: list[str] = []
            for col_idx, cell in enumerate(row):
                header = str(cell) if cell else ""
                headers.append(header)
                if is_sensitive_header(header):
                    sensitive_cols.append(col_idx)

            # If we found sensitive headers, extract data from below
            if sensitive_cols:
                # Get remaining rows after this header
                data_start = row_idx + 1
                data_rows = list(ws.iter_rows(
                    min_row=data_start + 1,  # +1 because iter_rows is 1-indexed
                    values_only=True
                ))

                for data_row in data_rows:
                    if not data_row:
                        continue
                    # Stop if we hit another header-like row or empty row
                    non_empty_data = [c for c in data_row if c is not None]
                    if len(non_empty_data) == 0:
                        break

                    for col_idx in sensitive_cols:
                        if col_idx < len(data_row):
                            cell_value = data_row[col_idx]
                            if cell_value is not None:
                                str_value = str(cell_value).strip()
                                if _is_valid_scrub_value(str_value):
                                    values.append(str_value)

                # Only process first header row found with sensitive columns
                break

    except Exception:
        pass

    return values


def extract_word_table_sensitive_values(file_path: Path) -> list[str]:
    """Extract values from sensitive columns in Word document tables.

    Args:
        file_path: Path to the Word document.

    Returns:
        List of values to scrub (from sensitive columns).
    """
    values_to_scrub: list[str] = []

    try:
        from docx import Document

        doc = Document(file_path)

        for table in doc.tables:
            if not table.rows:
                continue

            # Assume first row is header
            header_row = table.rows[0]
            headers = [cell.text.strip() for cell in header_row.cells]

            # Find sensitive columns
            sensitive_cols: list[int] = []
            for i, header in enumerate(headers):
                if is_sensitive_header(header):
                    sensitive_cols.append(i)

            # Extract values from sensitive columns
            for row in table.rows[1:]:  # Skip header row
                cells = row.cells
                for col_idx in sensitive_cols:
                    if col_idx < len(cells):
                        cell_value = cells[col_idx].text.strip()
                        if _is_valid_scrub_value(cell_value):
                            values_to_scrub.append(cell_value)

    except Exception:
        pass

    # Remove duplicates
    return list(set(v for v in values_to_scrub if v))
