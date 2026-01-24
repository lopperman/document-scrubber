"""Shared utilities for document processors."""

from __future__ import annotations

from pathlib import Path

from .base import BaseProcessor, ProcessResult
from .text import TextProcessor, CSVProcessor
from .office import DocxProcessor, XlsxProcessor, PptxProcessor
from .pdf import PDFProcessor

# Registry of all available processors
PROCESSORS: list[type[BaseProcessor]] = [
    TextProcessor,
    CSVProcessor,
    DocxProcessor,
    XlsxProcessor,
    PptxProcessor,
    PDFProcessor,
]

# Map extensions to processors
EXTENSION_MAP: dict[str, type[BaseProcessor]] = {}
for processor_cls in PROCESSORS:
    for ext in processor_cls.extensions:
        EXTENSION_MAP[ext] = processor_cls


def get_processor_for_file(path: Path) -> BaseProcessor | None:
    """Get appropriate processor for a file.

    Args:
        path: Path to file.

    Returns:
        Processor instance or None if no processor available.
    """
    ext = path.suffix.lower()
    processor_cls = EXTENSION_MAP.get(ext)
    if processor_cls:
        return processor_cls()
    return None


def is_supported_file(path: Path) -> bool:
    """Check if a file type is supported.

    Args:
        path: Path to check.

    Returns:
        True if file type is supported.
    """
    return path.suffix.lower() in EXTENSION_MAP


def get_supported_extensions() -> list[str]:
    """Get list of supported file extensions.

    Returns:
        List of extensions (with dots, e.g., ['.txt', '.docx']).
    """
    return list(EXTENSION_MAP.keys())
