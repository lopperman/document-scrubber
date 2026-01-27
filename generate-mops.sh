#!/bin/bash
#
# generate-mops.sh
# One-command MOP generation with automatic setup
#
# Usage: ./generate-mops.sh [count] [options]
#
# Options:
#   --team-min N    Minimum team members per MOP (default: 10)
#   --team-max N    Maximum team members per MOP (default: 50)
#   -o, --output    Output directory (default: TestData/GeneratedFiles)
#
# Examples:
#   ./generate-mops.sh 10                    # Generate 10 MOPs
#   ./generate-mops.sh 50 --team-min 20      # 50 MOPs with 20-50 team members
#   ./generate-mops.sh 100 --team-max 30     # 100 MOPs with 10-30 team members
#   ./generate-mops.sh 25 -o ./my-output     # Output to custom directory

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CODE_EXECUTOR_DIR="${SCRIPT_DIR}/code-executor"
TEST_DATA_DIR="${SCRIPT_DIR}/TestData"

# Default values
COUNT=${1:-10}
TEAM_MIN=10
TEAM_MAX=50
OUTPUT_DIR=""

# Parse optional arguments
shift 2>/dev/null || true
while [[ $# -gt 0 ]]; do
    case $1 in
        --team-min)
            TEAM_MIN="$2"
            shift 2
            ;;
        --team-max)
            TEAM_MAX="$2"
            shift 2
            ;;
        -o|--output)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Set default output directory if not specified
if [ -z "$OUTPUT_DIR" ]; then
    OUTPUT_DIR="${TEST_DATA_DIR}/GeneratedFiles"
fi

# Convert relative path to absolute
if [[ "$OUTPUT_DIR" != /* ]]; then
    OUTPUT_DIR="$(pwd)/${OUTPUT_DIR}"
fi

echo "========================================"
echo "  MOP Generator"
echo "========================================"
echo ""

# Step 1: Check for Node.js
echo "[1/5] Checking Node.js..."
if ! command -v node &> /dev/null; then
    echo "ERROR: Node.js is required but not installed."
    echo "Install from: https://nodejs.org/"
    exit 1
fi

NODE_VERSION=$(node -v | cut -d'v' -f2 | cut -d'.' -f1)
if [ "$NODE_VERSION" -lt 18 ]; then
    echo "ERROR: Node.js 18+ required (found: $(node -v))"
    exit 1
fi
echo "  Found Node.js $(node -v)"

# Step 2: Download test data if needed
echo ""
echo "[2/5] Checking test data..."
NEED_DATA=false

if [ ! -f "${TEST_DATA_DIR}/people-100000.csv" ]; then
    NEED_DATA=true
fi
if [ ! -f "${TEST_DATA_DIR}/customers-100000.csv" ]; then
    NEED_DATA=true
fi
if [ ! -f "${TEST_DATA_DIR}/organizations-100000.csv" ]; then
    NEED_DATA=true
fi

if [ "$NEED_DATA" = true ]; then
    echo "  Downloading test data files..."
    mkdir -p "${TEST_DATA_DIR}"

    if [ ! -f "${TEST_DATA_DIR}/customers-100000.csv" ]; then
        echo "    - customers-100000.csv"
        curl -sL "https://drive.google.com/uc?id=1N1xoxgcw2K3d-49tlchXAWw4wuxLj7EV&export=download" \
            -o "${TEST_DATA_DIR}/customers-100000.csv"
    fi

    if [ ! -f "${TEST_DATA_DIR}/people-100000.csv" ]; then
        echo "    - people-100000.csv"
        curl -sL "https://drive.google.com/uc?id=1NW7EnwxuY6RpMIxOazRVibOYrZfMjsb2&export=download" \
            -o "${TEST_DATA_DIR}/people-100000.csv"
    fi

    if [ ! -f "${TEST_DATA_DIR}/organizations-100000.csv" ]; then
        echo "    - organizations-100000.csv"
        curl -sL "https://drive.google.com/uc?id=1g4wqEIsKyiBWeCAwd0wEkiC4Psc4zwFu&export=download" \
            -o "${TEST_DATA_DIR}/organizations-100000.csv"
    fi
    echo "  Test data downloaded."
else
    echo "  Test data already present."
fi

# Step 3: Install dependencies if needed
echo ""
echo "[3/5] Checking dependencies..."
if [ ! -d "${CODE_EXECUTOR_DIR}/node_modules" ]; then
    echo "  Installing npm packages..."
    cd "${CODE_EXECUTOR_DIR}"
    npm install --silent
    cd "${SCRIPT_DIR}"
    echo "  Dependencies installed."
else
    echo "  Dependencies already installed."
fi

# Step 4: Build if needed
echo ""
echo "[4/5] Checking build..."
if [ ! -d "${CODE_EXECUTOR_DIR}/dist" ]; then
    echo "  Building TypeScript..."
    cd "${CODE_EXECUTOR_DIR}"
    npm run build --silent
    cd "${SCRIPT_DIR}"
    echo "  Build complete."
else
    echo "  Build already exists."
fi

# Step 5: Generate MOPs
echo ""
echo "[5/5] Generating ${COUNT} MOP files..."
echo "      Team size: ${TEAM_MIN}-${TEAM_MAX} members"
echo ""

mkdir -p "${OUTPUT_DIR}"

node -e "
const { loadPool } = require('${CODE_EXECUTOR_DIR}/dist/data/index.js');
const { generateMOPBatch, writeMOPBatch } = require('${CODE_EXECUTOR_DIR}/dist/excel/index.js');

async function generate() {
    await loadPool('${TEST_DATA_DIR}');

    const mops = generateMOPBatch(${COUNT}, {
        teamSize: { min: ${TEAM_MIN}, max: ${TEAM_MAX} }
    });

    const files = await writeMOPBatch(mops, '${OUTPUT_DIR}');

    console.log('Generated ' + files.length + ' MOP files:');
    console.log('');
    files.forEach(f => console.log('  ' + f));
}

generate().catch(err => {
    console.error('Error:', err.message);
    process.exit(1);
});
"

echo ""
echo "========================================"
echo "  Complete!"
echo "========================================"
echo ""
echo "Output directory: ${OUTPUT_DIR}"
echo ""
echo "To test with document-scrubber:"
echo "  python -m document_scrubber ${OUTPUT_DIR}/"
