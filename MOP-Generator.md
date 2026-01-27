# MOP Generator

Created by Paul Brower on 2026-01-26 8:20 PM

Generate realistic Method of Procedure (MOP) Excel documents with embedded PII for testing the document-scrubber.

## Why Use This?

The MOP Generator creates test documents that simulate real-world MOPs with realistic PII scattered throughout:
- **Structured data** (tables with names, phones, emails)
- **Unstructured text** (paragraphs with embedded contact info)

This lets you test document-scrubber's ability to detect and scrub PII in both contexts without using actual sensitive documents.

## Prerequisites

- Node.js 18+
- curl (for downloading test data)

## Quick Start

Generate MOPs with a single command:

```bash
./generate-mops.sh 10
```

This will:
1. Check for Node.js 18+
2. Download test data CSVs if needed (~43MB)
3. Install npm dependencies if needed
4. Build the generator if needed
5. Generate 10 MOP Excel files (~14KB each)

## Usage

```bash
# Generate 10 MOPs (default)
./generate-mops.sh 10

# Generate 50 MOPs with larger teams (20-50 members)
./generate-mops.sh 50 --team-min 20

# Generate 100 MOPs with smaller teams (10-30 members)
./generate-mops.sh 100 --team-max 30

# Custom team size range
./generate-mops.sh 25 --team-min 15 --team-max 40

# Custom output directory
./generate-mops.sh 10 -o ./my-mops
./generate-mops.sh 50 --output /path/to/output
```

### Options

| Option | Description | Default |
|--------|-------------|---------|
| `--team-min N` | Minimum team members per MOP | 10 |
| `--team-max N` | Maximum team members per MOP | 50 |
| `-o, --output` | Output directory | TestData/GeneratedFiles |

## Output

Files are saved to `TestData/GeneratedFiles/` (or your specified directory):
```
MOP_ABC-1234_1769480385562.xlsx   (~14KB)
MOP_XYZ-5678_1769480385563.xlsx   (~14KB)
```

**Size estimates:** 100 MOPs ≈ 1.4MB

## Generated Excel Structure

Each MOP file contains 5 sheets with realistic PII:

| Sheet | Content |
|-------|---------|
| **Cover** | Title, project code, prepared by (name/phone/email), approved by |
| **Team List** | Table with Name, Role, Phone, Email, Organization columns |
| **Scope & Description** | Paragraphs with embedded names, emails, phone numbers |
| **Risk Assessment** | Risk items with owner names and contact info in mitigation text |
| **Notes & Comments** | Timestamped entries referencing team members by name/contact |

### Sample Unstructured PII

The Scope & Description sheet contains paragraphs like:

```
Technical implementation will be led by Monica Harding from Acme Corp.
Monica Harding can be reached at monica.harding@example.net or by phone
at 555-234-5678. In case of unavailability, please contact Paul Shelton
(555-345-6789) as the backup technical contact.
```

Risk Assessment mitigations include:

```
Weekly risk review meetings led by Cindy Cross (cindy.cross@example.org).
Escalate immediately if risk materializes.
```

## Testing with Document Scrubber

After generating MOPs:

```bash
# Scrub all generated files
python -m document_scrubber TestData/GeneratedFiles/

# Scrub a single file
python -m document_scrubber TestData/GeneratedFiles/MOP_ABC-1234.xlsx
```

## Cleanup

Remove generated files:

```bash
rm TestData/GeneratedFiles/*.xlsx
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `permission denied: ./generate-mops.sh` | Run `chmod +x generate-mops.sh` |
| `Data pool not loaded` | Test data CSVs missing - delete `TestData/` and re-run |
| `Node.js 18+ required` | Upgrade Node.js from https://nodejs.org/ |
| `curl: command not found` | Install curl via your package manager |

## Data Source

Test data (names, emails, phones, companies) is synthetic data from [Datablist](https://www.datablist.com/learn/csv/download-sample-csv-files) - no real PII is used.

---

## Advanced Usage

### Direct Node.js API

For programmatic control:

```bash
node -e "
const { loadPool } = require('./code-executor/dist/data/index.js');
const { generateMOPBatch, writeMOPBatch } = require('./code-executor/dist/excel/index.js');

async function generate() {
  await loadPool('./TestData');

  const mops = generateMOPBatch(10, {
    teamSize: { min: 15, max: 40 },
    riskCount: { min: 5, max: 12 },
    noteCount: { min: 3, max: 8 }
  });

  const files = await writeMOPBatch(mops, './TestData/GeneratedFiles');
  files.forEach(f => console.log(f));
}

generate();
"
```

### Configuration Options

```javascript
generateMOP({
  teamSize: { min: 10, max: 50 },   // Team members per MOP (default: 10-50)
  riskCount: { min: 5, max: 15 },   // Risk assessment items (default: 5-15)
  noteCount: { min: 3, max: 10 }    // Timestamped notes (default: 3-10)
})
```

### Manual Setup

If you prefer manual setup instead of the script:

```bash
# 1. Download test data
./GetSourceTestData.sh

# 2. Build generator
cd code-executor
npm install
npm run build
```

### Sandbox API Reference

When using `executeInSandbox()`:

**data**
- `data.loadPool()` - Load CSV data (call first)
- `data.getRandomPeople(n)` - Get n random people
- `data.getRandomCustomers(n)` - Get n random customers
- `data.getRandomOrganizations(n)` - Get n random organizations

**mop**
- `mop.generate(options?)` - Generate single MOP document
- `mop.generateBatch(count, options?)` - Generate multiple MOPs

**excel**
- `excel.write(mop, filename?)` - Write single Excel file
- `excel.writeBatch(mops)` - Write multiple Excel files
