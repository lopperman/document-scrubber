# Document Scrubber

A CLI tool to scrub sensitive information (PII, network data) from documents while maintaining a persistent, idempotent mapping dictionary for reversibility and consistency.

## Features

- **Supported Document Types**: Word (.docx), Excel (.xlsx), PowerPoint (.pptx), PDF, TXT, CSV
- **Auto-Detection**: Automatically detects and scrubs:
  - IP addresses (IPv4, IPv6, CIDR notation)
  - Email addresses
  - Phone numbers
  - Hostnames and device names
  - Credentials (passwords, tokens, API keys)
  - Quoted text
- **User-Provided Values**: Scrub custom client names, person names, and other values
- **Idempotent**: Same input always produces same scrubbed output
- **Persistent Mapping**: JSON dictionary tracks all original→scrubbed mappings
- **Dry-Run Mode**: Preview changes without modifying files
- **Office Document Handling**: Extracts Office documents to XML folders for inspection

## Installation

```bash
pip install -e .
```

## Usage

### Scrubbing Documents

```bash
# Scrub a single file
doc-scrubber scrub document.docx --output ./scrubbed/

# Scrub with dry-run preview
doc-scrubber scrub document.docx --output ./scrubbed/ --dry-run

# Scrub with additional values
doc-scrubber scrub document.docx --output ./scrubbed/ --values "Acme Corp,John Smith"

# Scrub a directory recursively
doc-scrubber scrub ./documents/ --output ./scrubbed/ --recursive

# Skip interactive prompts
doc-scrubber scrub document.docx --output ./scrubbed/ --no-prompt
```

### Managing the Mapping Dictionary

```bash
# List all mappings
doc-scrubber mapping list

# Search mappings
doc-scrubber mapping search "john"

# Add a custom mapping
doc-scrubber mapping add "real name" "fake name"

# Delete a mapping
doc-scrubber mapping delete "real name"

# Export/import mappings
doc-scrubber mapping export mappings_backup.json
doc-scrubber mapping import mappings_backup.json
```

### Document Status and History

```bash
# Check if a file has been processed
doc-scrubber status document.docx

# View processing history
doc-scrubber history
```

## How It Works

1. **Detection**: The scrubber scans documents for sensitive patterns (IPs, emails, phones, etc.)
2. **Mapping Lookup**: For each detected value, it checks the persistent mapping dictionary
3. **Generation**: If no mapping exists, a new scrubbed value is generated
4. **Replacement**: Values are replaced in the document with guillemet-wrapped markers (e.g., `«10.0.0.1»`)
5. **Persistence**: All mappings are saved to ensure consistency across sessions

### Guillemet Markers

All scrubbed values are wrapped in guillemets (`«»`) to:
- Prevent re-scrubbing of already-scrubbed values
- Visually identify placeholder values
- Mark AI-safe replacement text

## Output Formats

- **Text/CSV**: Scrubbed content in same format
- **Office Documents**: Extracted to folders with scrubbed XML files
- **PDF**: Extracted text output (PDF reconstruction is complex)

## Data Files

By default, data files are stored in `./data/`:
- `mappings.json`: Persistent scrub mappings
- `documents.json`: Document processing history

Override with `--data-dir`:
```bash
doc-scrubber --data-dir ~/.doc_scrubber scrub document.docx --output ./out/
```
