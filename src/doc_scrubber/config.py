"""Configuration and paths for doc_scrubber."""

from __future__ import annotations

from pathlib import Path

# Default data directory (relative to package or configurable)
DEFAULT_DATA_DIR = Path(__file__).parent.parent.parent.parent / "data"

# File paths
MAPPINGS_FILE = "mappings.json"
DOCUMENTS_FILE = "documents.json"

# Guillemet markers for scrubbed values
GUILLEMET_LEFT = "«"
GUILLEMET_RIGHT = "»"

# Supported file extensions
SUPPORTED_EXTENSIONS = {
    ".docx": "docx",
    ".xlsx": "xlsx",
    ".pptx": "pptx",
    ".pdf": "pdf",
    ".txt": "text",
    ".csv": "csv",
}


class Config:
    """Configuration manager for doc_scrubber."""

    def __init__(self, data_dir: Path | None = None):
        """Initialize configuration.

        Args:
            data_dir: Directory for data files. Defaults to ./data relative to project.
        """
        self._data_dir = Path(data_dir) if data_dir else DEFAULT_DATA_DIR

    @property
    def data_dir(self) -> Path:
        """Get the data directory, creating it if needed."""
        self._data_dir.mkdir(parents=True, exist_ok=True)
        return self._data_dir

    @property
    def mappings_path(self) -> Path:
        """Get the path to the mappings file."""
        return self.data_dir / MAPPINGS_FILE

    @property
    def documents_path(self) -> Path:
        """Get the path to the documents tracking file."""
        return self.data_dir / DOCUMENTS_FILE


# Global default config instance
_default_config: Config | None = None


def get_config() -> Config:
    """Get the default configuration instance."""
    global _default_config
    if _default_config is None:
        _default_config = Config()
    return _default_config


def set_config(config: Config) -> None:
    """Set the default configuration instance."""
    global _default_config
    _default_config = config


def wrap_guillemets(value: str) -> str:
    """Wrap a value in guillemets."""
    return f"{GUILLEMET_LEFT}{value}{GUILLEMET_RIGHT}"


def unwrap_guillemets(value: str) -> str:
    """Remove guillemets from a value if present."""
    if value.startswith(GUILLEMET_LEFT) and value.endswith(GUILLEMET_RIGHT):
        return value[1:-1]
    return value


def is_guillemet_wrapped(value: str) -> bool:
    """Check if a value is wrapped in guillemets."""
    return value.startswith(GUILLEMET_LEFT) and value.endswith(GUILLEMET_RIGHT)
