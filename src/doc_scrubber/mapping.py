"""Persistent mapping dictionary management."""

from __future__ import annotations

import fcntl
import json
from pathlib import Path
from typing import Iterator

from .config import get_config, wrap_guillemets, is_guillemet_wrapped


class MappingDict:
    """Persistent dictionary for original→scrubbed value mappings.

    Keys are stored lowercase for case-insensitive matching.
    Values are stored with guillemet wrappers.
    """

    def __init__(self, path: Path | None = None):
        """Initialize mapping dictionary.

        Args:
            path: Path to the mappings JSON file. Defaults to config path.
        """
        self._path = path or get_config().mappings_path
        self._data: dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        """Load mappings from disk."""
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
        """Save mappings to disk with file locking."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)

    def _normalize_key(self, key: str) -> str:
        """Normalize key for case-insensitive lookup."""
        return key.lower().strip()

    def get(self, key: str) -> str | None:
        """Get scrubbed value for a key (case-insensitive).

        Args:
            key: Original value to look up.

        Returns:
            Scrubbed value with guillemets, or None if not found.
        """
        return self._data.get(self._normalize_key(key))

    def add(self, key: str, value: str) -> None:
        """Add a mapping (key=original, value=scrubbed).

        Args:
            key: Original value.
            value: Scrubbed replacement value (will be auto-wrapped in guillemets).
        """
        normalized_key = self._normalize_key(key)
        # Auto-wrap value in guillemets if not already
        if not is_guillemet_wrapped(value):
            value = wrap_guillemets(value)
        self._data[normalized_key] = value
        self._save()

    def delete(self, key: str) -> bool:
        """Delete a mapping by key.

        Args:
            key: Original value to delete.

        Returns:
            True if deleted, False if not found.
        """
        normalized_key = self._normalize_key(key)
        if normalized_key in self._data:
            del self._data[normalized_key]
            self._save()
            return True
        return False

    def search(self, query: str) -> list[tuple[str, str]]:
        """Search for mappings containing query in key or value.

        Args:
            query: Search string (case-insensitive).

        Returns:
            List of (key, value) tuples matching the query.
        """
        query_lower = query.lower()
        results = []
        for key, value in self._data.items():
            if query_lower in key.lower() or query_lower in value.lower():
                results.append((key, value))
        return results

    def __contains__(self, key: str) -> bool:
        """Check if key exists (case-insensitive)."""
        return self._normalize_key(key) in self._data

    def __len__(self) -> int:
        """Return number of mappings."""
        return len(self._data)

    def __iter__(self) -> Iterator[tuple[str, str]]:
        """Iterate over all (key, value) pairs."""
        return iter(self._data.items())

    def items(self) -> Iterator[tuple[str, str]]:
        """Return iterator over (key, value) pairs."""
        return iter(self._data.items())

    def keys(self) -> Iterator[str]:
        """Return iterator over keys."""
        return iter(self._data.keys())

    def values(self) -> Iterator[str]:
        """Return iterator over values."""
        return iter(self._data.values())

    def export_to_file(self, path: Path) -> None:
        """Export mappings to a file.

        Args:
            path: Path to export file.
        """
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def import_from_file(self, path: Path, overwrite: bool = False) -> int:
        """Import mappings from a file.

        Args:
            path: Path to import file.
            overwrite: If True, overwrite existing keys. If False, skip them.

        Returns:
            Number of mappings imported.
        """
        with open(path, "r", encoding="utf-8") as f:
            imported_data = json.load(f)

        count = 0
        for key, value in imported_data.items():
            normalized_key = self._normalize_key(key)
            if overwrite or normalized_key not in self._data:
                # Ensure value is wrapped in guillemets
                if not is_guillemet_wrapped(value):
                    value = wrap_guillemets(value)
                self._data[normalized_key] = value
                count += 1

        self._save()
        return count

    def reload(self) -> None:
        """Reload mappings from disk."""
        self._load()


# Global mapping instance
_mapping: MappingDict | None = None


def get_mapping() -> MappingDict:
    """Get the global mapping dictionary instance."""
    global _mapping
    if _mapping is None:
        _mapping = MappingDict()
    return _mapping


def reset_mapping() -> None:
    """Reset the global mapping instance (for testing)."""
    global _mapping
    _mapping = None
