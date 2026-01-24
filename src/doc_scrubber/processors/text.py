"""Text and CSV document processors."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from .base import BaseProcessor, ProcessResult
from ..scrubber import ScrubResult


class TextProcessor(BaseProcessor):
    """Processor for plain text files."""

    extensions = [".txt"]

    def process(
        self,
        input_path: Path,
        output_path: Path,
        user_values: list[str] | None = None,
        dry_run: bool = False,
    ) -> ProcessResult:
        """Process a text file.

        Args:
            input_path: Path to input text file.
            output_path: Path for output file.
            user_values: Additional values to scrub.
            dry_run: If True, don't write output.

        Returns:
            ProcessResult with status and details.
        """
        try:
            # Read input file
            with open(input_path, "r", encoding="utf-8") as f:
                content = f.read()

            # Scrub content
            result = self.scrubber.scrub_text(content, user_values, dry_run=dry_run)

            # Write output if not dry run
            if not dry_run:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                with open(output_path, "w", encoding="utf-8") as f:
                    f.write(result.scrubbed_text)

            return ProcessResult(
                source_path=input_path,
                output_path=output_path,
                doc_type="txt",
                success=True,
                scrub_results=[result],
            )

        except Exception as e:
            return ProcessResult(
                source_path=input_path,
                output_path=output_path,
                doc_type="txt",
                success=False,
                error=str(e),
            )


class CSVProcessor(BaseProcessor):
    """Processor for CSV files."""

    extensions = [".csv"]

    def process(
        self,
        input_path: Path,
        output_path: Path,
        user_values: list[str] | None = None,
        dry_run: bool = False,
    ) -> ProcessResult:
        """Process a CSV file.

        Preserves CSV structure while scrubbing cell contents.

        Args:
            input_path: Path to input CSV file.
            output_path: Path for output file.
            user_values: Additional values to scrub.
            dry_run: If True, don't write output.

        Returns:
            ProcessResult with status and details.
        """
        try:
            scrub_results: list[ScrubResult] = []

            # Detect dialect
            with open(input_path, "r", encoding="utf-8", newline="") as f:
                sample = f.read(8192)
                f.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample)
                except csv.Error:
                    dialect = csv.excel  # type: ignore

            # Read and process CSV
            with open(input_path, "r", encoding="utf-8", newline="") as f:
                reader = csv.reader(f, dialect=dialect)
                rows = list(reader)

            # Scrub each cell
            scrubbed_rows = []
            for row in rows:
                scrubbed_row = []
                for cell in row:
                    if cell:
                        result = self.scrubber.scrub_text(
                            cell, user_values, dry_run=dry_run
                        )
                        scrubbed_row.append(result.scrubbed_text)
                        if result.replacements:
                            scrub_results.append(result)
                    else:
                        scrubbed_row.append(cell)
                scrubbed_rows.append(scrubbed_row)

            # Write output if not dry run
            if not dry_run:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                with open(output_path, "w", encoding="utf-8", newline="") as f:
                    writer = csv.writer(f, dialect=dialect)
                    writer.writerows(scrubbed_rows)

            return ProcessResult(
                source_path=input_path,
                output_path=output_path,
                doc_type="csv",
                success=True,
                scrub_results=scrub_results,
            )

        except Exception as e:
            return ProcessResult(
                source_path=input_path,
                output_path=output_path,
                doc_type="csv",
                success=False,
                error=str(e),
            )
