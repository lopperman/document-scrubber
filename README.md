# Document Scrubber
*Created by Paul Brower on 2026-01-24 3:59 PM*

A CLI tool to scrub sensitive information from documents using local AI (Ollama). Maintains a persistent mapping dictionary for consistency across documents.

## Features

- **Local AI Detection**: Uses Ollama + llama3.2 to detect:
  - People names (various formats)
  - Company/organization names
  - Physical addresses
  - Network device names
  - Contract numbers
  - Passwords and API keys
- **Regex Detection**: Automatically detects:
  - IP addresses (IPv4, IPv6, CIDR notation)
  - Email addresses
  - Phone numbers
  - Hostnames
- **Supported Documents**: Word (.docx), Excel (.xlsx), PowerPoint (.pptx), PDF, TXT, CSV
- **Persistent Mapping**: Same input always produces same scrubbed output
- **Exclusions**: Specify company names to exclude from scrubbing
- **Dry-Run Mode**: Preview changes before applying

## Prerequisites

This tool requires [Ollama](https://ollama.com) to be installed and running:

```bash
# Install Ollama
brew install ollama

# Start the service
brew services start ollama

# Pull the required model
ollama pull llama3.2
```

## Installation

```bash
pip install -e .
```

## Usage

### Scrubbing Documents

```bash
# Scrub a single file
scrub document.xlsx

# Scrub a folder (recursive)
scrub ./documents/

# Preview what would be scrubbed
scrub document.xlsx --dry-run

# Specify output directory
scrub document.xlsx -o ./output/

# Exclude your company from scrubbing
scrub document.xlsx -x "Acme Corp" -x "Acme Corporation"
```

### Managing the Dictionary

```bash
# List all mappings
scrub dictionary list

# Search for a value
scrub dictionary search "john"

# Add a custom mapping
scrub dictionary add "Real Name" "Fake Name"

# Delete a mapping
scrub dictionary delete "Real Name"

# Export/import
scrub dictionary export backup.json
scrub dictionary import backup.json
```

### Other Commands

```bash
# Check if a file was processed
scrub status document.xlsx

# View processing history
scrub history
```

## How It Works

1. **LLM Detection**: Text is sent to local Ollama model to identify names, companies, addresses
2. **Regex Detection**: Patterns like IPs, emails, phones are detected via regex
3. **Mapping Lookup**: Each detected value is checked against the persistent dictionary
4. **Generation**: New values get scrubbed replacements (e.g., `Person1`, `Company1`, `10.0.0.1`)
5. **Replacement**: Values are replaced with guillemet-wrapped markers (e.g., `«Person1»`)
6. **Persistence**: All mappings are saved to ensure consistency across sessions

### Guillemet Markers

Scrubbed values are wrapped in guillemets (`«»`) to:
- Prevent re-scrubbing of already-scrubbed values
- Visually identify placeholder values
- Enable potential reversal if needed

## Output

- **Office Documents**: Repackaged as `scrubbed_<filename>.xlsx` (or `.docx`, `.pptx`)
- **Text/CSV**: Scrubbed content placed in `scrubbed/` folder
- **PDF**: Extracted as text (PDF editing is limited)

## Data Files

By default, data files are stored in `./data/`:
- `mappings.json`: Persistent scrub mappings
- `documents.json`: Document processing history

Override with `--data-dir`:
```bash
scrub --data-dir ~/.doc_scrubber document.xlsx
```

## Generating Test Documents

Need realistic documents with PII to test the scrubber? The MOP Generator creates Method of Procedure Excel files with embedded names, emails, phones, and organizations in both structured tables and unstructured text.

```bash
# Generate 10 test MOPs
./generate-mops.sh 10

# Generate 100 MOPs with custom team sizes
./generate-mops.sh 100 --team-min 20 --team-max 40
```

See [MOP-Generator.md](MOP-Generator.md) for full documentation.

## MCP Server Integration

The Document Scrubber includes an MCP (Model Context Protocol) server that allows AI assistants like Claude to scrub documents directly. This enables conversational document processing without manual CLI usage.

### Available MCP Tools

| Tool | Description |
|------|-------------|
| `scrub_document` | Scrub sensitive information from files or directories |
| `scrub_status` | Check if a file has been processed |
| `dictionary_search` | Search the mapping dictionary for specific entries |
| `dictionary_list` | List all original→scrubbed mappings |

### Setup

1. Build the MCP server:
   ```bash
   cd scrubber-mcp-server
   npm install
   npm run build
   ```

2. Add to your Claude Code MCP configuration (e.g., `~/.claude.json`):
   ```json
   {
     "mcpServers": {
       "document-scrubber": {
         "command": "node",
         "args": ["/path/to/document-scrubber/scrubber-mcp-server/dist/index.js"],
         "env": {
           "PROJECT_DIR": "/path/to/document-scrubber"
         }
       }
     }
   }
   ```

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `PROJECT_DIR` | Path to the document-scrubber project | Current working directory |
| `DATA_DIR` | Path to data directory (mappings, history) | `PROJECT_DIR/data` |
| `PYTHON_PATH` | Path to Python interpreter | `python` |

### Usage Examples

Once configured, you can ask Claude to scrub documents conversationally:

- "Scrub the file at `/path/to/document.xlsx`"
- "Preview what would be scrubbed in this folder without making changes"
- "Check if `report.docx` has already been processed"
- "Search the dictionary for entries containing 'Smith'"
- "Show me all the current mappings"

## Privacy

All processing happens locally:
- Document content is analyzed by the local Ollama model
- No data is sent to external services
- The LLM runs entirely on your machine
