"""Document tracking for processed files."""

from __future__ import annotations

import fcntl
import json
from datetime import datetime
from pathlib import Path
from typing import Iterator

from .config import get_config


class DocumentTracker:
    """Track which documents have been processed."""

    def __init__(self, path: Path | None = None):
        """Initialize document tracker.

        Args:
            path: Path to the documents tracking JSON file.
        """
        self._path = path or get_config().documents_path
        self._data: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        """Load tracking data from disk."""
        if self._path.exists():
            with open(self._path, "r", encoding="utf-8") as f:
                fcntl.flock(f.fileno(), fcntl.LOCK_SH)
                try:
                    self._data = json.load(f)
                except json.JSONDecodeError:
                    self._data = {}
                finally:
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        else:
            self._data = {}

    def _save(self) -> None:
        """Save tracking data to disk."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)

    def record(
        self,
        source_path: Path,
        output_path: Path,
        doc_type: str,
        status: str = "scrubbed",
    ) -> None:
        """Record a processed document.

        Args:
            source_path: Original file path.
            output_path: Output file/directory path.
            doc_type: Document type (docx, xlsx, etc.).
            status: Processing status.
        """
        key = str(source_path.resolve())
        self._data[key] = {
            "output_path": str(output_path.resolve()),
            "scrubbed_at": datetime.now().isoformat(),
            "type": doc_type,
            "status": status,
        }
        self._save()

    def get_status(self, source_path: Path) -> dict | None:
        """Get status for a source file.

        Args:
            source_path: Path to check.

        Returns:
            Status dict or None if not found.
        """
        key = str(source_path.resolve())
        return self._data.get(key)

    def is_processed(self, source_path: Path) -> bool:
        """Check if a file has been processed.

        Args:
            source_path: Path to check.

        Returns:
            True if file has been processed.
        """
        return self.get_status(source_path) is not None

    def get_output_path(self, source_path: Path) -> Path | None:
        """Get the output path for a processed file.

        Args:
            source_path: Original file path.

        Returns:
            Output path or None if not processed.
        """
        status = self.get_status(source_path)
        if status:
            return Path(status["output_path"])
        return None

    def history(self, limit: int | None = None) -> list[tuple[str, dict]]:
        """Get processing history sorted by time.

        Args:
            limit: Maximum number of entries to return.

        Returns:
            List of (source_path, status_dict) tuples.
        """
        items = list(self._data.items())
        # Sort by scrubbed_at timestamp (most recent first)
        items.sort(key=lambda x: x[1].get("scrubbed_at", ""), reverse=True)
        if limit:
            items = items[:limit]
        return items

    def __len__(self) -> int:
        """Return number of tracked documents."""
        return len(self._data)

    def __iter__(self) -> Iterator[tuple[str, dict]]:
        """Iterate over all tracked documents."""
        return iter(self._data.items())

    def reload(self) -> None:
        """Reload tracking data from disk."""
        self._load()


# Global tracker instance
_tracker: DocumentTracker | None = None


def get_tracker() -> DocumentTracker:
    """Get the global document tracker instance."""
    global _tracker
    if _tracker is None:
        _tracker = DocumentTracker()
    return _tracker


def reset_tracker() -> None:
    """Reset the global tracker instance (for testing)."""
    global _tracker
    _tracker = None
