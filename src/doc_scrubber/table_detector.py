"""Table and column header detection for structured scrubbing."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, auto

# Sensitive column headers that trigger automatic scrubbing of all values in the column
# These are matched case-insensitively and support partial matching
SENSITIVE_HEADERS = [
    # Device/Server identifiers
    "device name",
    "device",
    "hostname",
    "host name",
    "host",
    "server name",
    "server",
    "machine name",
    "machine",
    "computer name",
    "computer",
    "node name",
    "node",
    "asset name",
    "asset",
    "system name",
    "vm name",
    "virtual machine",

    # Network identifiers
    "ip address",
    "ip addr",
    "ip",
    "ipv4",
    "ipv6",
    "ip v4",
    "ip v6",
    "source ip",
    "dest ip",
    "destination ip",
    "target ip",
    "management ip",
    "mgmt ip",
    "device ip",
    "subnet",
    "subnet mask",
    "gateway",
    "default gateway",
    "dns server",
    "dns",
    "mac address",
    "mac addr",
    "mac",
    "fqdn",
    "fully qualified domain name",
    "domain name",
    "domain",
    "vlan",
    "network",
    "interface",
    "port",

    # Contact information
    "email",
    "e-mail",
    "email address",
    "e-mail address",
    "phone",
    "phone number",
    "telephone",
    "mobile",
    "cell",
    "fax",
    "contact",
    "contact name",
    "contact email",
    "contact phone",

    # Person identifiers
    "name",
    "full name",
    "first name",
    "last name",
    "username",
    "user name",
    "user",
    "login",
    "login name",
    "account",
    "account name",
    "owner",
    "assigned to",
    "created by",
    "modified by",
    "author",
    "requestor",
    "requester",
    "approver",
    "manager",
    "admin",
    "administrator",
    "contributor",
    "reviewer",
    "engineer",
    "architect",
    "implementer",
    "resource",
    "technician",
    "tech",
    "analyst",
    "specialist",
    "consultant",
    "cut author",
    "cut implementer",
    "project manager",
    "delivery resource",
    "support engineer",

    # Credentials
    "password",
    "passwd",
    "pwd",
    "secret",
    "token",
    "api key",
    "api_key",
    "apikey",
    "access key",
    "private key",
    "credential",
    "auth",
    "authentication",

    # Location/Organization
    "location",
    "site",
    "building",
    "floor",
    "room",
    "rack",
    "department",
    "dept",
    "organization",
    "org",
    "company",
    "client",
    "customer",
    "tenant",

    # URLs and paths
    "url",
    "uri",
    "link",
    "path",
    "file path",
    "folder",
    "directory",
    "share",
    "unc path",
    "webex",
    "conference bridge",
    "bridge",

    # Project identifiers
    "project number",
    "project name",
    "project",
    "ticket",
    "ticket number",
    "case number",
    "case",
    "incident",
    "change request",
    "crq",
    "work order",
    "wo number",
    "reference",
    "ref",

    # Description fields that often contain sensitive data
    "device description",
    "description",
    "comments",
    "notes",
    "remarks",
    "details",
]

# Compile patterns for efficient matching
_header_patterns: list[re.Pattern] | None = None


def _get_header_patterns() -> list[re.Pattern]:
    """Get compiled regex patterns for header matching."""
    global _header_patterns
    if _header_patterns is None:
        _header_patterns = []
        for header in SENSITIVE_HEADERS:
            # Create pattern that matches the header as a whole word/phrase
            # Allow for variations like underscores, extra spaces, etc.
            pattern_str = header.replace(" ", r"[\s_-]*")
            pattern = re.compile(rf"\b{pattern_str}\b", re.IGNORECASE)
            _header_patterns.append(pattern)
    return _header_patterns


def is_sensitive_header(header: str) -> bool:
    """Check if a column header indicates sensitive data.

    Args:
        header: Column header text to check.

    Returns:
        True if the header matches a sensitive pattern.
    """
    if not header or not header.strip():
        return False

    header = header.strip()

    for pattern in _get_header_patterns():
        if pattern.search(header):
            return True

    return False


def find_sensitive_headers(headers: list[str]) -> list[tuple[int, str]]:
    """Find which headers in a list are sensitive.

    Args:
        headers: List of column header strings.

    Returns:
        List of (index, header) tuples for sensitive headers.
    """
    sensitive = []
    for i, header in enumerate(headers):
        if is_sensitive_header(header):
            sensitive.append((i, header))
    return sensitive


@dataclass
class TableInfo:
    """Information about a detected table."""

    headers: list[str]
    sensitive_columns: list[int]  # Indices of columns with sensitive headers
    row_count: int
    start_row: int = 0
    start_col: int = 0
    name: str | None = None  # Table/ListObject name if available
