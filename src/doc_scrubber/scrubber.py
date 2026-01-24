"""Core scrubbing logic."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

from .config import wrap_guillemets, is_guillemet_wrapped
from .detectors import Detection, DetectionType, detect_all, find_user_value_matches
from .mapping import MappingDict, get_mapping


@dataclass
class ScrubResult:
    """Result of a scrub operation."""

    original_text: str
    scrubbed_text: str
    replacements: list[tuple[str, str]]  # List of (original, replacement) pairs
    new_mappings: list[tuple[str, str]]  # Newly created mappings


class ValueGenerator:
    """Generates scrubbed replacement values."""

    def __init__(self):
        self._counters: dict[str, int] = {
            "first_name": 0,
            "last_name": 0,
            "company": 0,
            "email": 0,
            "ip": 0,
            "phone": 0,
            "hostname": 0,
            "credential": 0,
            "text": 0,
        }
        # Seed random for reproducibility within a session
        self._rng = random.Random(42)

    def _next_counter(self, category: str) -> int:
        """Get and increment counter for a category."""
        self._counters[category] += 1
        return self._counters[category]

    def generate_ip(self, original: str) -> str:
        """Generate a replacement IP address.

        Preserves format (IPv4/IPv6, CIDR notation).
        """
        # Check for CIDR notation
        cidr_suffix = ""
        ip_part = original
        if "/" in original:
            ip_part, cidr_suffix = original.rsplit("/", 1)
            cidr_suffix = "/" + cidr_suffix

        # Check if IPv6
        if ":" in ip_part:
            # Simple IPv6 replacement
            counter = self._next_counter("ip")
            replacement = f"fd00::{counter}"
        else:
            # IPv4 replacement using 10.x.x.x range
            counter = self._next_counter("ip")
            # Distribute across octets
            b1 = 10
            b2 = (counter // 65536) % 256
            b3 = (counter // 256) % 256
            b4 = counter % 256
            replacement = f"{b1}.{b2}.{b3}.{b4}"

        return replacement + cidr_suffix

    def generate_email(self, original: str) -> str:
        """Generate a replacement email address."""
        counter = self._next_counter("email")
        return f"user{counter}@example.com"

    def generate_phone(self, original: str) -> str:
        """Generate a replacement phone number preserving format."""
        counter = self._next_counter("phone")

        # Preserve the format of the original
        result = []
        digit_index = 0
        # Generate consistent replacement digits
        replacement_digits = f"{100 + counter:03d}{200 + counter:03d}{3000 + counter:04d}"

        for char in original:
            if char.isdigit():
                if digit_index < len(replacement_digits):
                    result.append(replacement_digits[digit_index])
                    digit_index += 1
                else:
                    result.append("0")
            else:
                result.append(char)

        return "".join(result)

    def generate_hostname(self, original: str) -> str:
        """Generate a replacement hostname."""
        counter = self._next_counter("hostname")

        # Try to preserve structure (e.g., server-prod-01 -> server-prod-XX)
        # Check if it ends with numbers
        match = re.match(r"^(.+?)(\d+)$", original)
        if match:
            prefix = match.group(1)
            # Replace the numeric suffix
            return f"host{counter}-{len(prefix)}"

        return f"host{counter}.example.local"

    def generate_credential(self, original: str) -> str:
        """Generate a replacement credential value."""
        counter = self._next_counter("credential")
        # Generate a consistent-length replacement
        return f"REDACTED_{counter}"

    def generate_name(self, original: str, is_first: bool = True) -> str:
        """Generate a replacement name."""
        if is_first:
            counter = self._next_counter("first_name")
            return f"First{counter}"
        else:
            counter = self._next_counter("last_name")
            return f"Last{counter}"

    def generate_company(self, original: str) -> str:
        """Generate a replacement company name."""
        counter = self._next_counter("company")
        return f"Company{counter}"

    def generate_text(self, original: str) -> str:
        """Generate a generic text replacement."""
        counter = self._next_counter("text")
        return f"Text{counter}"

    def generate_for_detection(self, detection: Detection) -> str:
        """Generate appropriate replacement based on detection type."""
        if detection.detection_type == DetectionType.IP_ADDRESS:
            return self.generate_ip(detection.value)
        elif detection.detection_type == DetectionType.EMAIL:
            return self.generate_email(detection.value)
        elif detection.detection_type == DetectionType.PHONE:
            return self.generate_phone(detection.value)
        elif detection.detection_type == DetectionType.HOSTNAME:
            return self.generate_hostname(detection.value)
        elif detection.detection_type == DetectionType.CREDENTIAL:
            return self.generate_credential(detection.value)
        elif detection.detection_type == DetectionType.QUOTED_TEXT:
            return self.generate_text(detection.value)
        else:
            return self.generate_text(detection.value)


class Scrubber:
    """Main scrubber class for processing text."""

    # Values that should never be scrubbed or added to the mapping
    SKIP_VALUES = {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10",
                   "yes", "no", "true", "false", "none", "null", "n/a", "tbd", "na",
                   "ok", "pm", "am"}

    def __init__(self, mapping: MappingDict | None = None):
        """Initialize scrubber.

        Args:
            mapping: Mapping dictionary to use. Defaults to global mapping.
        """
        self.mapping = mapping or get_mapping()
        self.generator = ValueGenerator()

    def _should_skip_value(self, value: str) -> bool:
        """Check if a value should not be scrubbed.

        Args:
            value: Value to check.

        Returns:
            True if the value should be skipped.
        """
        if not value:
            return True

        # Skip very short values
        if len(value) <= 2:
            return True

        # Skip known skip values
        if value.lower() in self.SKIP_VALUES:
            return True

        # Skip pure numeric values
        cleaned = value.replace(".", "").replace("-", "").replace(",", "").replace(" ", "")
        if cleaned.isdigit():
            return True

        return False

    def get_or_create_replacement(self, detection: Detection) -> str:
        """Get existing replacement from mapping or create new one.

        Args:
            detection: The detection to get/create replacement for.

        Returns:
            Replacement value (with guillemets).
        """
        # Check if already in mapping
        existing = self.mapping.get(detection.value)
        if existing:
            return existing

        # Generate new replacement
        replacement = self.generator.generate_for_detection(detection)
        wrapped = wrap_guillemets(replacement)

        # Add to mapping
        self.mapping.add(detection.value, replacement)

        return wrapped

    def scrub_text(
        self,
        text: str,
        user_values: list[str] | None = None,
        dry_run: bool = False,
    ) -> ScrubResult:
        """Scrub sensitive information from text.

        Args:
            text: Text to scrub.
            user_values: Additional user-provided values to scrub.
            dry_run: If True, don't modify mapping dictionary.

        Returns:
            ScrubResult with original text, scrubbed text, and replacement info.
        """
        user_values = user_values or []
        replacements: list[tuple[str, str]] = []
        new_mappings: list[tuple[str, str]] = []

        # Collect all detections
        detections = detect_all(text)

        # Add user-provided value matches (filter out invalid values first)
        if user_values:
            valid_user_values = [v for v in user_values if not self._should_skip_value(v)]
            if valid_user_values:
                user_detections = find_user_value_matches(text, valid_user_values)
                detections.extend(user_detections)

        # Also check for any existing mapping keys in the text
        for key, value in self.mapping.items():
            # Skip short/invalid keys that shouldn't be scrubbed
            if self._should_skip_value(key):
                continue

            # Find all occurrences of this key in text (case-insensitive)
            pattern = re.compile(re.escape(key), re.IGNORECASE)
            for match in pattern.finditer(text):
                # Check if this position overlaps with existing detections
                overlaps = any(
                    not (match.end() <= d.start or match.start() >= d.end)
                    for d in detections
                )
                if not overlaps and not is_guillemet_wrapped(
                    text[max(0, match.start() - 1) : match.end() + 1]
                ):
                    detections.append(
                        Detection(
                            value=match.group(),
                            detection_type=DetectionType.USER_PROVIDED,
                            start=match.start(),
                            end=match.end(),
                        )
                    )

        # Sort detections by position (reverse order for replacement)
        detections.sort(key=lambda d: d.start, reverse=True)

        # Remove overlapping detections (keep first/longest)
        seen_positions: set[int] = set()
        unique_detections: list[Detection] = []
        for d in sorted(detections, key=lambda x: (x.start, -(x.end - x.start))):
            if not any(pos in seen_positions for pos in range(d.start, d.end)):
                unique_detections.append(d)
                seen_positions.update(range(d.start, d.end))

        # Sort in reverse order for replacement
        unique_detections.sort(key=lambda d: d.start, reverse=True)

        # Apply replacements
        scrubbed = text
        for detection in unique_detections:
            # Skip values that shouldn't be scrubbed
            if self._should_skip_value(detection.value):
                continue

            # Check if already wrapped in guillemets
            if is_guillemet_wrapped(
                scrubbed[max(0, detection.start - 1) : detection.end + 1]
            ):
                continue

            # Get or create replacement
            was_new = detection.value.lower() not in [
                k.lower() for k in self.mapping.keys()
            ]

            if dry_run and was_new:
                # In dry run, generate but don't save
                replacement = wrap_guillemets(
                    self.generator.generate_for_detection(detection)
                )
            else:
                replacement = self.get_or_create_replacement(detection)

            if was_new:
                new_mappings.append((detection.value, replacement))

            replacements.append((detection.value, replacement))

            # Apply replacement preserving case if possible
            original_value = scrubbed[detection.start : detection.end]
            final_replacement = self._match_case(original_value, replacement)

            scrubbed = scrubbed[: detection.start] + final_replacement + scrubbed[detection.end :]

        return ScrubResult(
            original_text=text,
            scrubbed_text=scrubbed,
            replacements=replacements,
            new_mappings=new_mappings,
        )

    def _match_case(self, original: str, replacement: str) -> str:
        """Try to match the case pattern of original in replacement.

        Args:
            original: Original text with case pattern to match.
            replacement: Replacement text to adjust.

        Returns:
            Replacement with adjusted case.
        """
        # If replacement is already wrapped in guillemets, preserve them
        if is_guillemet_wrapped(replacement):
            inner = replacement[1:-1]
            if original.isupper():
                return wrap_guillemets(inner.upper())
            elif original.islower():
                return wrap_guillemets(inner.lower())
            elif original.istitle():
                return wrap_guillemets(inner.title())
        return replacement

    def preview_scrub(
        self, text: str, user_values: list[str] | None = None
    ) -> list[tuple[str, str, DetectionType]]:
        """Preview what would be scrubbed without making changes.

        Args:
            text: Text to analyze.
            user_values: Additional user-provided values to scrub.

        Returns:
            List of (original_value, replacement_value, detection_type) tuples.
        """
        result = self.scrub_text(text, user_values, dry_run=True)
        preview = []
        for orig, repl in result.replacements:
            # Find detection type
            detections = detect_all(text) + find_user_value_matches(
                text, user_values or []
            )
            det_type = DetectionType.USER_PROVIDED
            for d in detections:
                if d.value.lower() == orig.lower():
                    det_type = d.detection_type
                    break
            preview.append((orig, repl, det_type))
        return preview
