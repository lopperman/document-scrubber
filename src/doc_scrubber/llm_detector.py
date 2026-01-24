"""LLM-based entity detection using local Ollama models."""

from __future__ import annotations

import json
import subprocess
import re
from dataclasses import dataclass
from typing import Iterator
from enum import Enum, auto


class LLMEntityType(Enum):
    """Types of entities detected by LLM."""
    PERSON = auto()
    COMPANY = auto()
    ADDRESS = auto()
    NETWORK_DEVICE = auto()
    CONTRACT_NUMBER = auto()
    PASSWORD = auto()
    API_KEY = auto()


@dataclass
class LLMDetection:
    """A detected entity from LLM analysis."""
    value: str
    entity_type: LLMEntityType


# Default model to use
DEFAULT_MODEL = "llama3.2"

# Chunk size for text processing (in characters)
DEFAULT_CHUNK_SIZE = 2000

# Exclusions - entities that should not be flagged for scrubbing
# Add your own company name here to prevent it from being scrubbed
DEFAULT_EXCLUSIONS: set[str] = set()


def check_ollama_available() -> bool:
    """Check if Ollama is installed and running.

    Returns:
        True if Ollama is available, False otherwise.
    """
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def check_model_available(model: str = DEFAULT_MODEL) -> bool:
    """Check if a specific model is available in Ollama.

    Args:
        model: Model name to check.

    Returns:
        True if model is available, False otherwise.
    """
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode == 0:
            return model in result.stdout
    except Exception:
        pass
    return False


def _query_ollama(prompt: str, model: str = DEFAULT_MODEL, timeout: int = 60) -> list[str]:
    """Send a query to Ollama and parse JSON array response.

    Args:
        prompt: The prompt to send.
        model: Model to use.
        timeout: Timeout in seconds.

    Returns:
        List of extracted strings, or empty list on error.
    """
    try:
        result = subprocess.run(
            ["ollama", "run", model, prompt],
            capture_output=True,
            text=True,
            timeout=timeout
        )
        response = result.stdout.strip()

        # Try to parse JSON array from response
        start = response.find('[')
        end = response.rfind(']') + 1
        if start >= 0 and end > start:
            items = json.loads(response[start:end])
            # Filter to only strings
            return [x for x in items if isinstance(x, str) and x.strip()]

        return []

    except (subprocess.TimeoutExpired, json.JSONDecodeError, Exception):
        return []


def find_people(text: str, model: str = DEFAULT_MODEL) -> list[str]:
    """Find person names in text.

    Args:
        text: Text to analyze.
        model: Ollama model to use.

    Returns:
        List of detected person names.
    """
    prompt = f'''Identify all people's names in this text. Include full names, partial names, first names, last names, and nicknames.
Return as JSON array: ["name1", "name2"]
Return [] if none found.

Text: {text}'''
    return _query_ollama(prompt, model)


def find_companies(text: str, model: str = DEFAULT_MODEL) -> list[str]:
    """Find company and organization names in text.

    Args:
        text: Text to analyze.
        model: Ollama model to use.

    Returns:
        List of detected company/organization names.
    """
    prompt = f'''Identify all company and organization names in this text. Include corporations, firms, institutions, and acronyms that are company names.
Return as JSON array: ["company1", "company2"]
Return [] if none found.

Text: {text}'''
    return _query_ollama(prompt, model)


def find_addresses(text: str, model: str = DEFAULT_MODEL) -> list[str]:
    """Find physical/mailing addresses in text.

    Args:
        text: Text to analyze.
        model: Ollama model to use.

    Returns:
        List of detected addresses.
    """
    prompt = f'''Identify all physical addresses, street addresses, and mailing addresses in this text.
Return as JSON array: ["123 Main St, City, ST 12345", "address2"]
Return [] if none found.

Text: {text}'''
    return _query_ollama(prompt, model)


def find_network_devices(text: str, model: str = DEFAULT_MODEL) -> list[str]:
    """Find network device names and hostnames in text.

    Args:
        text: Text to analyze.
        model: Ollama model to use.

    Returns:
        List of detected device names.
    """
    prompt = f'''Identify all network device names, server names, hostnames, router names, switch names, and infrastructure device identifiers in this text.
Return as JSON array: ["server-prod-01", "device2"]
Return [] if none found.

Text: {text}'''
    return _query_ollama(prompt, model)


def find_contract_numbers(text: str, model: str = DEFAULT_MODEL) -> list[str]:
    """Find contract numbers, agreement IDs, and reference numbers in text.

    Args:
        text: Text to analyze.
        model: Ollama model to use.

    Returns:
        List of detected contract/reference numbers.
    """
    prompt = f'''Identify all contract numbers, agreement numbers, reference numbers, order numbers, and project identifiers in this text.
Look for patterns like "Contract #12345", "MSA-2024-001", "PO-12345", "Project ABC-123".
Return as JSON array: ["contract1", "number2"]
Return [] if none found.

Text: {text}'''
    return _query_ollama(prompt, model)


def find_passwords(text: str, model: str = DEFAULT_MODEL) -> list[str]:
    """Find passwords mentioned in text (in natural language context).

    Args:
        text: Text to analyze.
        model: Ollama model to use.

    Returns:
        List of detected password values.
    """
    prompt = f'''Identify any passwords, passphrases, or secret credentials mentioned in this text.
Look for patterns like "password is xyz", "use password: abc", "the credential is 123".
Return ONLY the password/credential values as JSON array: ["password1", "secret2"]
Return [] if none found.

Text: {text}'''
    return _query_ollama(prompt, model)


def find_api_keys(text: str, model: str = DEFAULT_MODEL) -> list[str]:
    """Find API keys and tokens in text.

    Args:
        text: Text to analyze.
        model: Ollama model to use.

    Returns:
        List of detected API keys/tokens.
    """
    prompt = f'''Identify any API keys, access tokens, bearer tokens, or authentication tokens in this text.
Look for patterns like "api_key=xxx", "Bearer xxx", "token: xxx", or long alphanumeric strings that appear to be keys.
Return ONLY the key/token values as JSON array: ["key1", "token2"]
Return [] if none found.

Text: {text}'''
    return _query_ollama(prompt, model)


def chunk_text(text: str, chunk_size: int = DEFAULT_CHUNK_SIZE) -> list[str]:
    """Split text into chunks for LLM processing.

    Attempts to break at sentence boundaries when possible.

    Args:
        text: Text to chunk.
        chunk_size: Target size for each chunk.

    Returns:
        List of text chunks.
    """
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    current_pos = 0

    while current_pos < len(text):
        # Get a chunk of approximately chunk_size
        end_pos = min(current_pos + chunk_size, len(text))

        # If we're not at the end, try to break at a sentence boundary
        if end_pos < len(text):
            # Look for sentence-ending punctuation followed by whitespace
            chunk = text[current_pos:end_pos]

            # Find the last good break point (. ! ? followed by space or newline)
            last_break = -1
            for match in re.finditer(r'[.!?]\s', chunk):
                last_break = match.end()

            # If we found a break point in the latter half of the chunk, use it
            if last_break > chunk_size // 2:
                end_pos = current_pos + last_break
            else:
                # Fall back to breaking at whitespace
                last_space = chunk.rfind(' ')
                if last_space > chunk_size // 2:
                    end_pos = current_pos + last_space + 1

        chunks.append(text[current_pos:end_pos].strip())
        current_pos = end_pos

    return [c for c in chunks if c]  # Remove empty chunks


def detect_all_llm(
    text: str,
    model: str = DEFAULT_MODEL,
    exclusions: set[str] | None = None,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> list[LLMDetection]:
    """Run all LLM detection passes on text.

    Args:
        text: Text to analyze.
        model: Ollama model to use.
        exclusions: Set of values to exclude from results.
        chunk_size: Size of chunks for processing.

    Returns:
        List of all detected entities.
    """
    if exclusions is None:
        exclusions = DEFAULT_EXCLUSIONS

    # Normalize exclusions for case-insensitive matching
    exclusions_lower = {e.lower() for e in exclusions}

    all_detections: list[LLMDetection] = []
    seen_values: set[str] = set()

    # Chunk the text
    chunks = chunk_text(text, chunk_size)

    # Define detection functions and their entity types
    detectors = [
        (find_people, LLMEntityType.PERSON),
        (find_companies, LLMEntityType.COMPANY),
        (find_addresses, LLMEntityType.ADDRESS),
        (find_network_devices, LLMEntityType.NETWORK_DEVICE),
        (find_contract_numbers, LLMEntityType.CONTRACT_NUMBER),
        (find_passwords, LLMEntityType.PASSWORD),
        (find_api_keys, LLMEntityType.API_KEY),
    ]

    for chunk in chunks:
        for detector_func, entity_type in detectors:
            results = detector_func(chunk, model)

            for value in results:
                value = value.strip()

                # Skip empty or very short values
                if len(value) < 2:
                    continue

                # Skip exclusions (case-insensitive)
                if value.lower() in exclusions_lower:
                    continue

                # Skip duplicates (case-insensitive)
                if value.lower() in seen_values:
                    continue

                seen_values.add(value.lower())
                all_detections.append(LLMDetection(
                    value=value,
                    entity_type=entity_type,
                ))

    return all_detections


def detect_entities_in_text(
    text: str,
    model: str = DEFAULT_MODEL,
    exclusions: set[str] | None = None,
) -> dict[str, list[str]]:
    """Convenience function to detect all entities and return as dict.

    Args:
        text: Text to analyze.
        model: Ollama model to use.
        exclusions: Set of values to exclude.

    Returns:
        Dict mapping entity type names to lists of detected values.
    """
    detections = detect_all_llm(text, model, exclusions)

    result: dict[str, list[str]] = {
        "people": [],
        "companies": [],
        "addresses": [],
        "network_devices": [],
        "contract_numbers": [],
        "passwords": [],
        "api_keys": [],
    }

    type_to_key = {
        LLMEntityType.PERSON: "people",
        LLMEntityType.COMPANY: "companies",
        LLMEntityType.ADDRESS: "addresses",
        LLMEntityType.NETWORK_DEVICE: "network_devices",
        LLMEntityType.CONTRACT_NUMBER: "contract_numbers",
        LLMEntityType.PASSWORD: "passwords",
        LLMEntityType.API_KEY: "api_keys",
    }

    for detection in detections:
        key = type_to_key.get(detection.entity_type)
        if key:
            result[key].append(detection.value)

    return result
