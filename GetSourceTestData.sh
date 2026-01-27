#!/bin/bash
#
# GetSourceTestData.sh
# Downloads synthetic PII test datasets from Datablist for testing document-scrubber
#
# Datasets include:
#   - customers-100000.csv: 100k records with names, companies, phones, emails
#   - people-100000.csv: 100k records with names, phones, emails, DOB, job titles
#   - organizations-100000.csv: 100k company names with industry, country, etc.
#
# Source: https://www.datablist.com/learn/csv/download-sample-csv-files

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${SCRIPT_DIR}/TestData"

echo "Creating TestData directory..."
mkdir -p "${TARGET_DIR}"

echo ""
echo "Downloading synthetic PII test datasets from Datablist..."
echo ""

# Customers dataset (100,000 records)
# Fields: Index, Customer Id, First Name, Last Name, Company, City, Country, Phone 1, Phone 2, Email, Subscription Date, Website
echo "[1/3] Downloading customers-100000.csv..."
curl -L "https://drive.google.com/uc?id=1N1xoxgcw2K3d-49tlchXAWw4wuxLj7EV&export=download" \
    -o "${TARGET_DIR}/customers-100000.csv"

# People dataset (100,000 records)
# Fields: Index, User Id, First Name, Last Name, Sex, Email, Phone, Date of birth, Job Title
echo "[2/3] Downloading people-100000.csv..."
curl -L "https://drive.google.com/uc?id=1NW7EnwxuY6RpMIxOazRVibOYrZfMjsb2&export=download" \
    -o "${TARGET_DIR}/people-100000.csv"

# Organizations dataset (100,000 records)
# Fields: Index, Organization Id, Name, Website, Country, Description, Founded, Industry, Number of employees
echo "[3/3] Downloading organizations-100000.csv..."
curl -L "https://drive.google.com/uc?id=1g4wqEIsKyiBWeCAwd0wEkiC4Psc4zwFu&export=download" \
    -o "${TARGET_DIR}/organizations-100000.csv"

echo ""
echo "Download complete. Files saved to: ${TARGET_DIR}"
echo ""
ls -lh "${TARGET_DIR}"/*.csv
