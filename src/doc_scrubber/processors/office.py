"""Office document processors (docx, xlsx, pptx)."""

from __future__ import annotations

import re
import shutil
import uuid
import zipfile
from pathlib import Path

from .base import BaseProcessor, ProcessResult
from ..scrubber import ScrubResult


class OfficeProcessor(BaseProcessor):
    """Base processor for Office documents (zip-based XML formats)."""

    # XML file extensions to process within the archive
    XML_EXTENSIONS = {".xml", ".rels"}

    # Files/paths to skip entirely (structural files with no user content)
    SKIP_FILES = {
        "[Content_Types].xml",
        "_rels/.rels",
    }

    # Path patterns to skip (structural directories)
    SKIP_PATH_PATTERNS = [
        re.compile(r"_rels/"),  # All relationship files
        re.compile(r"docProps/"),  # Document properties (handled separately)
        re.compile(r"customXml/"),  # Custom XML parts
        re.compile(r"docMetadata/"),  # Document metadata
        re.compile(r"xl/theme/"),  # Excel themes
        re.compile(r"xl/printerSettings/"),  # Printer settings
        re.compile(r"xl/worksheets/"),  # Excel worksheets (text content is in sharedStrings)
        re.compile(r"xl/externalLinks/"),  # Excel external links
        re.compile(r"xl/drawings/"),  # Excel drawings
        re.compile(r"word/theme/"),  # Word themes
        re.compile(r"ppt/theme/"),  # PowerPoint themes
        re.compile(r"ppt/slideMasters/"),  # PowerPoint slide masters
        re.compile(r"ppt/slideLayouts/"),  # PowerPoint slide layouts
        re.compile(r"xl/styles\.xml$"),  # Excel styles
        re.compile(r"xl/calcChain\.xml$"),  # Excel calculation chain
        re.compile(r"xl/workbook\.xml$"),  # Excel workbook structure
        re.compile(r"word/styles\.xml$"),  # Word styles
        re.compile(r"word/settings\.xml$"),  # Word settings
        re.compile(r"word/fontTable\.xml$"),  # Word font table
        re.compile(r"word/webSettings\.xml$"),  # Word web settings
        re.compile(r"word/numbering\.xml$"),  # Word numbering
    ]

    def _should_skip_file(self, file_path: str) -> bool:
        """Check if a file should be skipped (structural, no user content).

        Args:
            file_path: Path within the archive.

        Returns:
            True if the file should not be processed.
        """
        # Check exact matches
        if file_path in self.SKIP_FILES:
            return True

        # Check path patterns
        for pattern in self.SKIP_PATH_PATTERNS:
            if pattern.search(file_path):
                return True

        return False

    def _extract_and_process(
        self,
        input_path: Path,
        output_dir: Path,
        user_values: list[str] | None = None,
        dry_run: bool = False,
    ) -> tuple[bool, str | None, list[ScrubResult]]:
        """Extract Office document and process XML files.

        Args:
            input_path: Path to Office document.
            output_dir: Directory to extract to.
            user_values: Additional values to scrub.
            dry_run: If True, don't write files.

        Returns:
            Tuple of (success, error_message, scrub_results).
        """
        scrub_results: list[ScrubResult] = []

        try:
            # Extract to output directory
            if not dry_run:
                output_dir.mkdir(parents=True, exist_ok=True)

            with zipfile.ZipFile(input_path, "r") as zf:
                if dry_run:
                    # Just read and analyze without extracting
                    for name in zf.namelist():
                        if Path(name).suffix.lower() in self.XML_EXTENSIONS:
                            # Skip structural files
                            if self._should_skip_file(name):
                                continue
                            content = zf.read(name).decode("utf-8", errors="replace")
                            # Use _scrub_xml_content for proper filtering
                            result = self._scrub_xml_content(content, user_values)
                            if result.replacements:
                                scrub_results.append(result)
                else:
                    # Extract all files
                    zf.extractall(output_dir)

            if not dry_run:
                # Process all XML files in extracted directory
                for xml_path in output_dir.rglob("*"):
                    if xml_path.suffix.lower() in self.XML_EXTENSIONS:
                        # Get relative path for skip check
                        rel_path = str(xml_path.relative_to(output_dir))
                        if self._should_skip_file(rel_path):
                            continue
                        self._process_xml_file(xml_path, user_values, scrub_results)

            return True, None, scrub_results

        except zipfile.BadZipFile:
            return False, f"Invalid or corrupted Office document: {input_path}", []
        except Exception as e:
            return False, str(e), []

    def _process_xml_file(
        self,
        xml_path: Path,
        user_values: list[str] | None,
        scrub_results: list[ScrubResult],
    ) -> None:
        """Process a single XML file in place.

        Args:
            xml_path: Path to XML file.
            user_values: Additional values to scrub.
            scrub_results: List to append results to.
        """
        try:
            with open(xml_path, "r", encoding="utf-8") as f:
                content = f.read()

            # Scrub the XML content
            # We need to be careful with XML - only scrub text content, not tags
            result = self._scrub_xml_content(content, user_values)

            if result.replacements:
                scrub_results.append(result)

            # Write back
            with open(xml_path, "w", encoding="utf-8") as f:
                f.write(result.scrubbed_text)

        except Exception:
            # Skip files that can't be processed
            pass

    # Patterns for content that should NOT be scrubbed in XML
    _SKIP_PATTERNS = [
        # XML schema/namespace URLs
        re.compile(r"^https?://schemas\.(openxmlformats\.org|microsoft\.com)/", re.IGNORECASE),
        re.compile(r"^https?://purl\.org/", re.IGNORECASE),
        re.compile(r"^https?://www\.w3\.org/", re.IGNORECASE),
        re.compile(r"^urn:", re.IGNORECASE),
        # Internal Office references
        re.compile(r"^rId\d+$"),  # Relationship IDs
        re.compile(r"^\.\./"),  # Relative paths
        re.compile(r"^/docProps/"),  # Document property paths
        re.compile(r"^/xl/"),  # Excel internal paths
        re.compile(r"^/word/"),  # Word internal paths
        re.compile(r"^/ppt/"),  # PowerPoint internal paths
        # Excel cell/range references
        re.compile(r"^[A-Z]{1,3}\d+$"),  # Single cell like A1, BC123
        re.compile(r"^[A-Z]{1,3}\d+:[A-Z]{1,3}\d+$"),  # Range like A1:D10
        re.compile(r"^\$?[A-Z]{1,3}\$?\d+$"),  # Absolute refs like $A$1
        # Content types and MIME types
        re.compile(r"^application/vnd\.", re.IGNORECASE),
        re.compile(r"^image/", re.IGNORECASE),
        # Pure numbers (integers, decimals, scientific notation)
        re.compile(r"^-?\d+$"),  # Integers
        re.compile(r"^-?\d+\.\d+$"),  # Decimals
        re.compile(r"^-?\d+\.?\d*[eE][+-]?\d+$"),  # Scientific notation
        # File extensions
        re.compile(r"^\.[a-z]{2,4}$", re.IGNORECASE),
        # XML entities and formatting codes
        re.compile(r"^&#\d+;$"),
        re.compile(r"^General$", re.IGNORECASE),  # Excel number format
        # Excel/Office formatting codes
        re.compile(r"^[#0.,;@%_*-]+$"),  # Number format codes
        re.compile(r"^(TRUE|FALSE)$", re.IGNORECASE),  # Boolean values
        # Common structural words
        re.compile(r"^(None|null|N/A|n/a|-|—)$"),  # Placeholder values
        # Color codes
        re.compile(r"^[0-9A-Fa-f]{6}$"),  # Hex colors without #
        re.compile(r"^#[0-9A-Fa-f]{6}$"),  # Hex colors with #
    ]

    def _should_skip_content(self, text: str) -> bool:
        """Check if text content should be skipped (not scrubbed).

        Args:
            text: Text content to check.

        Returns:
            True if the content should NOT be scrubbed.
        """
        text = text.strip()

        # Skip empty or whitespace-only
        if not text:
            return True

        # Skip very short content (likely structural)
        if len(text) <= 2:
            return True

        # Check against skip patterns
        for pattern in self._SKIP_PATTERNS:
            if pattern.match(text):
                return True

        return False

    def _scrub_xml_content(
        self, xml_content: str, user_values: list[str] | None
    ) -> ScrubResult:
        """Scrub text content within XML while preserving structure.

        Args:
            xml_content: XML content to scrub.
            user_values: Additional values to scrub.

        Returns:
            ScrubResult with scrubbed XML.
        """
        # Pattern to match text between tags (not inside < >)
        pattern = re.compile(r"(?<=>)[^<]+(?=<)")

        all_replacements: list[tuple[str, str]] = []
        all_new_mappings: list[tuple[str, str]] = []

        def replace_and_track(match: re.Match) -> str:
            text = match.group(0)

            # Skip content that shouldn't be scrubbed
            if self._should_skip_content(text):
                return text

            result = self.scrubber.scrub_text(text, user_values)
            all_replacements.extend(result.replacements)
            all_new_mappings.extend(result.new_mappings)
            return result.scrubbed_text

        scrubbed_xml = pattern.sub(replace_and_track, xml_content)

        return ScrubResult(
            original_text=xml_content,
            scrubbed_text=scrubbed_xml,
            replacements=all_replacements,
            new_mappings=all_new_mappings,
        )


class DocxProcessor(OfficeProcessor):
    """Processor for Word documents (.docx)."""

    extensions = [".docx"]

    def process(
        self,
        input_path: Path,
        output_path: Path,
        user_values: list[str] | None = None,
        dry_run: bool = False,
    ) -> ProcessResult:
        """Process a Word document.

        Extracts the docx (zip) to output_path directory and scrubs XML files.
        Automatically detects tables with sensitive column headers and scrubs
        all values in those columns.

        Args:
            input_path: Path to input .docx file.
            output_path: Directory for extracted/scrubbed content.
            user_values: Additional values to scrub.
            dry_run: If True, don't write output.

        Returns:
            ProcessResult with status and details.
        """
        # Extract values from tables with sensitive column headers
        from .table_extractor import extract_word_table_sensitive_values, extract_document_properties

        table_values = extract_word_table_sensitive_values(input_path)
        doc_props = extract_document_properties(input_path)

        # Combine with user-provided values
        all_values = list(user_values or []) + table_values + doc_props

        # Generate unique output directory if output_path is a directory
        if output_path.suffix:
            # User specified a file path, use parent as output dir
            output_dir = output_path.parent / f"{output_path.stem}_{uuid.uuid4().hex[:8]}"
        else:
            # User specified a directory
            output_dir = output_path / f"{input_path.stem}_{uuid.uuid4().hex[:8]}"

        success, error, scrub_results = self._extract_and_process(
            input_path, output_dir, all_values, dry_run
        )

        return ProcessResult(
            source_path=input_path,
            output_path=output_dir,
            doc_type="docx",
            success=success,
            error=error,
            scrub_results=scrub_results,
        )


class XlsxProcessor(OfficeProcessor):
    """Processor for Excel documents (.xlsx)."""

    extensions = [".xlsx"]

    def process(
        self,
        input_path: Path,
        output_path: Path,
        user_values: list[str] | None = None,
        dry_run: bool = False,
    ) -> ProcessResult:
        """Process an Excel document.

        Automatically detects tables and columns with sensitive headers
        (like "Device Name", "IP Address", etc.) and scrubs all values
        in those columns.

        Args:
            input_path: Path to input .xlsx file.
            output_path: Directory for extracted/scrubbed content.
            user_values: Additional values to scrub.
            dry_run: If True, don't write output.

        Returns:
            ProcessResult with status and details.
        """
        # Extract values from tables with sensitive column headers
        from .table_extractor import extract_excel_sensitive_values, extract_document_properties

        table_values = extract_excel_sensitive_values(input_path)
        doc_props = extract_document_properties(input_path)

        # Combine with user-provided values
        all_values = list(user_values or []) + table_values + doc_props

        if output_path.suffix:
            output_dir = output_path.parent / f"{output_path.stem}_{uuid.uuid4().hex[:8]}"
        else:
            output_dir = output_path / f"{input_path.stem}_{uuid.uuid4().hex[:8]}"

        success, error, scrub_results = self._extract_and_process(
            input_path, output_dir, all_values, dry_run
        )

        return ProcessResult(
            source_path=input_path,
            output_path=output_dir,
            doc_type="xlsx",
            success=success,
            error=error,
            scrub_results=scrub_results,
        )


class PptxProcessor(OfficeProcessor):
    """Processor for PowerPoint documents (.pptx)."""

    extensions = [".pptx"]

    def process(
        self,
        input_path: Path,
        output_path: Path,
        user_values: list[str] | None = None,
        dry_run: bool = False,
    ) -> ProcessResult:
        """Process a PowerPoint document.

        Args:
            input_path: Path to input .pptx file.
            output_path: Directory for extracted/scrubbed content.
            user_values: Additional values to scrub.
            dry_run: If True, don't write output.

        Returns:
            ProcessResult with status and details.
        """
        if output_path.suffix:
            output_dir = output_path.parent / f"{output_path.stem}_{uuid.uuid4().hex[:8]}"
        else:
            output_dir = output_path / f"{input_path.stem}_{uuid.uuid4().hex[:8]}"

        success, error, scrub_results = self._extract_and_process(
            input_path, output_dir, user_values, dry_run
        )

        return ProcessResult(
            source_path=input_path,
            output_path=output_dir,
            doc_type="pptx",
            success=success,
            error=error,
            scrub_results=scrub_results,
        )


def repackage_office_document(
    folder_path: Path,
    output_path: Path | None = None,
    original_name: str | None = None,
    extension: str | None = None,
) -> tuple[bool, Path | None, str | None]:
    """Repackage an extracted Office document folder back into a zip-based file.

    Args:
        folder_path: Path to the extracted folder containing Office document contents.
        output_path: Optional output path. If not provided, creates file next to folder.
        original_name: Original filename (without extension) for naming the output.
        extension: File extension (.docx, .xlsx, .pptx). Auto-detected if not provided.

    Returns:
        Tuple of (success, output_file_path, error_message).
    """
    try:
        folder_path = Path(folder_path)
        if not folder_path.is_dir():
            return False, None, f"Not a directory: {folder_path}"

        # Try to detect extension from folder contents
        if not extension:
            extension = _detect_office_type(folder_path)
            if not extension:
                return False, None, "Could not detect Office document type from folder contents"

        # Determine output filename
        if output_path:
            out_file = Path(output_path)
        else:
            # Use original name or folder name
            base_name = original_name or folder_path.name
            # Remove any UUID suffix from folder name (e.g., "filename_abc12345")
            if "_" in base_name and len(base_name.split("_")[-1]) == 8:
                base_name = "_".join(base_name.split("_")[:-1])
            out_file = folder_path.parent / f"scrubbed_{base_name}{extension}"

        # Create the zip file (Office documents are zip files)
        with zipfile.ZipFile(out_file, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in folder_path.rglob("*"):
                if file_path.is_file():
                    # Get relative path from folder root
                    arcname = file_path.relative_to(folder_path)
                    zf.write(file_path, arcname)

        return True, out_file, None

    except Exception as e:
        return False, None, str(e)


def _detect_office_type(folder_path: Path) -> str | None:
    """Detect Office document type from extracted folder contents.

    Args:
        folder_path: Path to extracted folder.

    Returns:
        Extension string (.docx, .xlsx, .pptx) or None if unknown.
    """
    # Check for characteristic files/folders
    contents = {p.name for p in folder_path.iterdir()}

    # Word documents have "word" folder
    if "word" in contents or (folder_path / "word").exists():
        return ".docx"

    # Excel documents have "xl" folder
    if "xl" in contents or (folder_path / "xl").exists():
        return ".xlsx"

    # PowerPoint documents have "ppt" folder
    if "ppt" in contents or (folder_path / "ppt").exists():
        return ".pptx"

    # Check deeper
    for subdir in folder_path.iterdir():
        if subdir.is_dir():
            if subdir.name == "word":
                return ".docx"
            elif subdir.name == "xl":
                return ".xlsx"
            elif subdir.name == "ppt":
                return ".pptx"

    return None
