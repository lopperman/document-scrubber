"""Base processor for document processing."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from ..scrubber import Scrubber, ScrubResult


@dataclass
class ProcessResult:
    """Result of processing a document."""

    source_path: Path
    output_path: Path
    doc_type: str
    success: bool
    error: str | None = None
    scrub_results: list[ScrubResult] | None = None


class BaseProcessor(ABC):
    """Abstract base class for document processors."""

    # File extensions this processor handles
    extensions: list[str] = []

    def __init__(self, scrubber: Scrubber | None = None):
        """Initialize processor.

        Args:
            scrubber: Scrubber instance to use. Creates default if not provided.
        """
        self.scrubber = scrubber or Scrubber()

    @abstractmethod
    def process(
        self,
        input_path: Path,
        output_path: Path,
        user_values: list[str] | None = None,
        dry_run: bool = False,
    ) -> ProcessResult:
        """Process a document.

        Args:
            input_path: Path to input document.
            output_path: Path for output (file or directory).
            user_values: Additional values to scrub.
            dry_run: If True, don't write output files.

        Returns:
            ProcessResult with status and details.
        """
        pass

    @classmethod
    def can_process(cls, path: Path) -> bool:
        """Check if this processor can handle a file.

        Args:
            path: Path to check.

        Returns:
            True if processor can handle this file type.
        """
        return path.suffix.lower() in cls.extensions

    def _get_doc_type(self, path: Path) -> str:
        """Get document type from path."""
        return path.suffix.lower().lstrip(".")
