"""Pattern detection for sensitive information."""

import re
from dataclasses import dataclass
from enum import Enum, auto
from typing import Iterator

from .config import GUILLEMET_LEFT, GUILLEMET_RIGHT


class DetectionType(Enum):
    """Types of detected sensitive information."""

    # Regex-detected types
    IP_ADDRESS = auto()
    EMAIL = auto()
    PHONE = auto()
    HOSTNAME = auto()
    CREDENTIAL = auto()
    QUOTED_TEXT = auto()
    USER_PROVIDED = auto()

    # LLM-detected types
    PERSON = auto()
    COMPANY = auto()
    ADDRESS = auto()
    NETWORK_DEVICE = auto()
    CONTRACT_NUMBER = auto()
    PASSWORD = auto()
    API_KEY = auto()


@dataclass
class Detection:
    """A detected sensitive value."""

    value: str
    detection_type: DetectionType
    start: int
    end: int
    context: str = ""  # Optional surrounding context


# Regex patterns for auto-detection
# Skip anything already wrapped in guillemets
GUILLEMET_PATTERN = re.compile(
    rf"{re.escape(GUILLEMET_LEFT)}[^{re.escape(GUILLEMET_RIGHT)}]+{re.escape(GUILLEMET_RIGHT)}"
)

# IPv4 address (with optional CIDR notation)
IPV4_PATTERN = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}"
    r"(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)"
    r"(?:/(?:3[0-2]|[12]?[0-9]))?\b"
)

# IPv6 address (simplified - covers most common formats)
IPV6_PATTERN = re.compile(
    r"\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b|"
    r"\b(?:[0-9a-fA-F]{1,4}:){1,7}:\b|"
    r"\b(?:[0-9a-fA-F]{1,4}:){1,6}:[0-9a-fA-F]{1,4}\b|"
    r"\b::(?:[0-9a-fA-F]{1,4}:){0,5}[0-9a-fA-F]{1,4}\b|"
    r"\b[0-9a-fA-F]{1,4}::(?:[0-9a-fA-F]{1,4}:){0,5}[0-9a-fA-F]{1,4}\b"
)

# Email address
EMAIL_PATTERN = re.compile(
    r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b"
)

# Phone numbers (various formats)
PHONE_PATTERN = re.compile(
    r"(?:\+?1[-.\s]?)?"  # Optional country code
    r"(?:\(?\d{3}\)?[-.\s]?)?"  # Area code
    r"\d{3}[-.\s]?\d{4}\b"  # Main number
)

# Hostname/FQDN patterns
HOSTNAME_PATTERN = re.compile(
    r"\b(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}\b"
)

# Server/device naming patterns (e.g., server-prod-01, hostname-dev)
DEVICE_NAME_PATTERN = re.compile(
    r"\b[a-zA-Z]+[-_](?:prod|dev|test|stage|uat|qa|dr|backup|primary|secondary|master|slave|node|server|db|web|app|api|cache|queue|worker)[-_]?\d*\b",
    re.IGNORECASE
)

# VMware/ESXi/vCenter style hostnames (e.g., H-TCVCF-ESXI091, VCSA-01, ESX-HOST-01)
VMWARE_HOSTNAME_PATTERN = re.compile(
    r"\b[A-Z]+-[A-Z0-9]+-(?:ESXI?|VCSA|VCF|NSX|VSAN|SRM|HCX|VROPS?|VREALIZE|TANZU)\d*\b",
    re.IGNORECASE
)

# Data center/infrastructure device patterns (switches, routers, firewalls)
INFRA_DEVICE_PATTERN = re.compile(
    r"\b(?:[A-Z]{2,4}[-_])?(?:SW|RTR|FW|LB|ASA|ISE|WLC|AP|NAS|SAN|UCS|FI|NEXUS|CAT|C\d{4})[-_]?[A-Z0-9]*[-_]?\d+\b",
    re.IGNORECASE
)

# SharePoint/OneDrive personal URL patterns (/_personal/username_company_com/)
SHAREPOINT_PERSONAL_PATTERN = re.compile(
    r"/_personal/([a-zA-Z0-9_]+_[a-zA-Z0-9_]+_[a-zA-Z]{2,})/",
    re.IGNORECASE
)

# Project/ticket number patterns (e.g., 10032882, PRJ-12345, INC0012345)
PROJECT_NUMBER_PATTERN = re.compile(
    r"\b(?:PRJ|INC|CHG|REQ|CRQ|SR|WO|TKT)?[-_]?\d{6,10}\b",
    re.IGNORECASE
)

# Credential patterns (password=xxx, token=xxx, etc.)
CREDENTIAL_PATTERN = re.compile(
    r"\b(?:password|passwd|pwd|token|api[_-]?key|secret|auth|bearer|credential|access[_-]?token)"
    r"\s*[=:]\s*"
    r"['\"]?([^\s'\"]+)['\"]?",
    re.IGNORECASE
)

# Quoted text pattern
QUOTED_TEXT_PATTERN = re.compile(r'"([^"]+)"')


def is_in_guillemets(text: str, start: int, end: int) -> bool:
    """Check if a position in text is within guillemet markers."""
    # Find all guillemet-wrapped sections
    for match in GUILLEMET_PATTERN.finditer(text):
        if match.start() <= start < match.end() or match.start() < end <= match.end():
            return True
    return False


def detect_ips(text: str) -> Iterator[Detection]:
    """Detect IP addresses in text."""
    for match in IPV4_PATTERN.finditer(text):
        if not is_in_guillemets(text, match.start(), match.end()):
            yield Detection(
                value=match.group(),
                detection_type=DetectionType.IP_ADDRESS,
                start=match.start(),
                end=match.end(),
            )

    for match in IPV6_PATTERN.finditer(text):
        if not is_in_guillemets(text, match.start(), match.end()):
            yield Detection(
                value=match.group(),
                detection_type=DetectionType.IP_ADDRESS,
                start=match.start(),
                end=match.end(),
            )


def detect_emails(text: str) -> Iterator[Detection]:
    """Detect email addresses in text."""
    for match in EMAIL_PATTERN.finditer(text):
        if not is_in_guillemets(text, match.start(), match.end()):
            yield Detection(
                value=match.group(),
                detection_type=DetectionType.EMAIL,
                start=match.start(),
                end=match.end(),
            )


def detect_phones(text: str) -> Iterator[Detection]:
    """Detect phone numbers in text."""
    for match in PHONE_PATTERN.finditer(text):
        if not is_in_guillemets(text, match.start(), match.end()):
            # Filter out likely false positives (e.g., version numbers)
            value = match.group()
            # Skip if it looks like a version (e.g., 1.2.3456)
            if re.match(r"^\d+\.\d+\.\d+$", value):
                continue
            yield Detection(
                value=value,
                detection_type=DetectionType.PHONE,
                start=match.start(),
                end=match.end(),
            )


# Domains that should NOT be detected as hostnames (structural/schema domains)
SKIP_HOSTNAME_DOMAINS = {
    # XML/Office schema domains
    "schemas.openxmlformats.org",
    "schemas.microsoft.com",
    "purl.org",
    "www.w3.org",
    "ns.adobe.com",
    "xmlpull.org",
    # Generic example domains
    "example.com",
    "example.org",
    "example.net",
    "domain.com",
    "localhost.localdomain",
}

# Patterns for domains to skip (regex for partial matching)
SKIP_HOSTNAME_PATTERNS = [
    re.compile(r"schemas\.[a-z]+\.(org|com)$", re.IGNORECASE),
    re.compile(r"\.xsd$", re.IGNORECASE),  # XML schema files
]


def detect_hostnames(text: str) -> Iterator[Detection]:
    """Detect hostnames and device names in text."""
    # FQDN hostnames
    for match in HOSTNAME_PATTERN.finditer(text):
        if not is_in_guillemets(text, match.start(), match.end()):
            value = match.group()
            value_lower = value.lower()

            # Skip known structural/schema domains
            if value_lower in SKIP_HOSTNAME_DOMAINS:
                continue

            # Skip domains that match skip patterns
            skip = False
            for pattern in SKIP_HOSTNAME_PATTERNS:
                if pattern.search(value_lower):
                    skip = True
                    break
            if skip:
                continue

            # Skip if it's likely part of an email (already detected)
            if match.start() > 0 and text[match.start() - 1] == "@":
                continue

            # Skip if it looks like a URL path component
            if match.start() > 0 and text[match.start() - 1] == "/":
                # Check if this is part of a URL
                before = text[max(0, match.start() - 10):match.start()]
                if "://" in before or before.endswith("/"):
                    continue

            yield Detection(
                value=value,
                detection_type=DetectionType.HOSTNAME,
                start=match.start(),
                end=match.end(),
            )

    # Device naming patterns
    for match in DEVICE_NAME_PATTERN.finditer(text):
        if not is_in_guillemets(text, match.start(), match.end()):
            yield Detection(
                value=match.group(),
                detection_type=DetectionType.HOSTNAME,
                start=match.start(),
                end=match.end(),
            )

    # VMware/ESXi style hostnames
    for match in VMWARE_HOSTNAME_PATTERN.finditer(text):
        if not is_in_guillemets(text, match.start(), match.end()):
            yield Detection(
                value=match.group(),
                detection_type=DetectionType.HOSTNAME,
                start=match.start(),
                end=match.end(),
            )

    # Infrastructure device names (switches, routers, etc.)
    for match in INFRA_DEVICE_PATTERN.finditer(text):
        if not is_in_guillemets(text, match.start(), match.end()):
            yield Detection(
                value=match.group(),
                detection_type=DetectionType.HOSTNAME,
                start=match.start(),
                end=match.end(),
            )


def detect_sharepoint_users(text: str) -> Iterator[Detection]:
    """Detect SharePoint/OneDrive personal URL usernames."""
    for match in SHAREPOINT_PERSONAL_PATTERN.finditer(text):
        if not is_in_guillemets(text, match.start(), match.end()):
            # Extract the username portion
            username = match.group(1)
            yield Detection(
                value=username,
                detection_type=DetectionType.CREDENTIAL,  # Treat as sensitive identifier
                start=match.start(1),
                end=match.end(1),
                context=match.group(0),
            )


def detect_credentials(text: str) -> Iterator[Detection]:
    """Detect credential patterns in text."""
    for match in CREDENTIAL_PATTERN.finditer(text):
        if not is_in_guillemets(text, match.start(), match.end()):
            # Get the full match (key=value) and the credential value
            full_match = match.group()
            credential_value = match.group(1)
            yield Detection(
                value=credential_value,
                detection_type=DetectionType.CREDENTIAL,
                start=match.start(1),  # Start of the credential value
                end=match.end(1),
                context=full_match,
            )


def detect_quoted_text(text: str) -> Iterator[Detection]:
    """Detect quoted text in documents."""
    for match in QUOTED_TEXT_PATTERN.finditer(text):
        if not is_in_guillemets(text, match.start(), match.end()):
            quoted_value = match.group(1)
            # Skip very short or purely numeric quoted values
            if len(quoted_value) < 2 or quoted_value.isdigit():
                continue
            yield Detection(
                value=quoted_value,
                detection_type=DetectionType.QUOTED_TEXT,
                start=match.start(1),
                end=match.end(1),
            )


def detect_all(text: str) -> list[Detection]:
    """Run all detectors on text and return unique detections.

    Returns detections sorted by position in text.
    """
    detections: list[Detection] = []
    seen_ranges: set[tuple[int, int]] = set()

    # Run all detectors
    for detector in [
        detect_ips,
        detect_emails,
        detect_phones,
        detect_hostnames,
        detect_credentials,
        detect_sharepoint_users,
        detect_quoted_text,
    ]:
        for detection in detector(text):
            # Avoid duplicate detections at same position
            range_key = (detection.start, detection.end)
            if range_key not in seen_ranges:
                seen_ranges.add(range_key)
                detections.append(detection)

    # Sort by position
    detections.sort(key=lambda d: (d.start, d.end))
    return detections


def find_user_value_matches(text: str, user_values: list[str]) -> list[Detection]:
    """Find matches for user-provided values in text.

    Supports partial matching - will find "Jonathan" if user provided "jon".

    Args:
        text: Text to search.
        user_values: List of user-provided values to find.

    Returns:
        List of detections for user-provided values.
    """
    detections: list[Detection] = []

    for user_value in user_values:
        if not user_value:
            continue

        # Case-insensitive search for the user value
        pattern = re.compile(re.escape(user_value), re.IGNORECASE)
        for match in pattern.finditer(text):
            if not is_in_guillemets(text, match.start(), match.end()):
                detections.append(
                    Detection(
                        value=match.group(),
                        detection_type=DetectionType.USER_PROVIDED,
                        start=match.start(),
                        end=match.end(),
                    )
                )

    # Sort by position and remove duplicates
    detections.sort(key=lambda d: (d.start, d.end))
    return detections
