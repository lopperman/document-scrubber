"""PDF document processor."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader, PdfWriter

from .base import BaseProcessor, ProcessResult
from ..scrubber import ScrubResult


class PDFProcessor(BaseProcessor):
    """Processor for PDF documents.

    Note: PDF scrubbing has limitations. This processor extracts text content
    and creates a new text-based output. Complex layouts, images, and
    formatting may not be fully preserved.
    """

    extensions = [".pdf"]

    def process(
        self,
        input_path: Path,
        output_path: Path,
        user_values: list[str] | None = None,
        dry_run: bool = False,
    ) -> ProcessResult:
        """Process a PDF document.

        Extracts text from PDF, scrubs it, and outputs as a text file.
        Full PDF reconstruction with scrubbed content is complex and
        may lose formatting.

        Args:
            input_path: Path to input PDF file.
            output_path: Path for output file (.txt will be appended).
            user_values: Additional values to scrub.
            dry_run: If True, don't write output.

        Returns:
            ProcessResult with status and details.
        """
        scrub_results: list[ScrubResult] = []

        try:
            reader = PdfReader(str(input_path))

            all_text_parts: list[str] = []

            for page_num, page in enumerate(reader.pages, 1):
                try:
                    text = page.extract_text() or ""
                    if text.strip():
                        # Scrub each page's text
                        result = self.scrubber.scrub_text(
                            text, user_values, dry_run=dry_run
                        )
                        all_text_parts.append(
                            f"--- Page {page_num} ---\n{result.scrubbed_text}"
                        )
                        if result.replacements:
                            scrub_results.append(result)
                except Exception:
                    all_text_parts.append(f"--- Page {page_num} ---\n[Error extracting text]")

            # Combine all pages
            scrubbed_content = "\n\n".join(all_text_parts)

            # Output as text file (PDF reconstruction is complex)
            if output_path.suffix.lower() == ".pdf":
                # Change extension to .txt since we're outputting text
                actual_output = output_path.with_suffix(".scrubbed.txt")
            else:
                actual_output = output_path

            if not dry_run:
                actual_output.parent.mkdir(parents=True, exist_ok=True)
                with open(actual_output, "w", encoding="utf-8") as f:
                    f.write(scrubbed_content)

            return ProcessResult(
                source_path=input_path,
                output_path=actual_output,
                doc_type="pdf",
                success=True,
                scrub_results=scrub_results,
            )

        except Exception as e:
            return ProcessResult(
                source_path=input_path,
                output_path=output_path,
                doc_type="pdf",
                success=False,
                error=str(e),
            )


class PDFTextProcessor(BaseProcessor):
    """Alternative PDF processor that outputs extracted text only.

    Use this when you only need the text content and don't need
    to preserve PDF format.
    """

    extensions = [".pdf"]

    def process(
        self,
        input_path: Path,
        output_path: Path,
        user_values: list[str] | None = None,
        dry_run: bool = False,
    ) -> ProcessResult:
        """Extract and scrub text from PDF.

        Args:
            input_path: Path to input PDF.
            output_path: Path for output text file.
            user_values: Additional values to scrub.
            dry_run: If True, don't write output.

        Returns:
            ProcessResult with status.
        """
        # Delegate to main processor
        processor = PDFProcessor(self.scrubber)
        return processor.process(input_path, output_path, user_values, dry_run)
