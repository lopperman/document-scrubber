/**
 * Excel file writer for MOP documents using ExcelJS
 */

import ExcelJS from 'exceljs';
import { join } from 'path';
import { mkdir } from 'fs/promises';
import type { MOPDocument } from './types.js';

const HEADER_STYLE: Partial<ExcelJS.Style> = {
  font: { bold: true, size: 12, color: { argb: 'FFFFFFFF' } },
  fill: {
    type: 'pattern',
    pattern: 'solid',
    fgColor: { argb: 'FF4472C4' },
  },
  alignment: { horizontal: 'center', vertical: 'middle' },
  border: {
    top: { style: 'thin' },
    left: { style: 'thin' },
    bottom: { style: 'thin' },
    right: { style: 'thin' },
  },
};

const CELL_STYLE: Partial<ExcelJS.Style> = {
  alignment: { vertical: 'top', wrapText: true },
  border: {
    top: { style: 'thin' },
    left: { style: 'thin' },
    bottom: { style: 'thin' },
    right: { style: 'thin' },
  },
};

function applyCellStyle(cell: ExcelJS.Cell, style: Partial<ExcelJS.Style>): void {
  if (style.font) cell.font = style.font;
  if (style.fill) cell.fill = style.fill as ExcelJS.Fill;
  if (style.alignment) cell.alignment = style.alignment;
  if (style.border) cell.border = style.border;
}

function createCoverSheet(workbook: ExcelJS.Workbook, mop: MOPDocument): void {
  const sheet = workbook.addWorksheet('Cover');
  sheet.columns = [
    { width: 25 },
    { width: 50 },
  ];

  // Title
  sheet.mergeCells('A1:B1');
  const titleCell = sheet.getCell('A1');
  titleCell.value = mop.cover.title;
  titleCell.font = { bold: true, size: 18 };
  titleCell.alignment = { horizontal: 'center', vertical: 'middle' };
  sheet.getRow(1).height = 40;

  // Subtitle
  sheet.mergeCells('A2:B2');
  const subtitleCell = sheet.getCell('A2');
  subtitleCell.value = 'Method of Procedure (MOP)';
  subtitleCell.font = { bold: true, size: 14 };
  subtitleCell.alignment = { horizontal: 'center' };
  sheet.getRow(2).height = 25;

  // Blank row
  sheet.getRow(3).height = 20;

  // Document info
  const info = [
    ['Project Code:', mop.cover.projectCode],
    ['Version:', mop.cover.version],
    ['Date:', mop.cover.date],
    ['', ''],
    ['Prepared By:', ''],
    ['Name:', mop.cover.preparedBy.name],
    ['Phone:', mop.cover.preparedBy.phone],
    ['Email:', mop.cover.preparedBy.email],
    ['', ''],
    ['Approved By:', ''],
    ['Name:', mop.cover.approvedBy.name],
    ['Phone:', mop.cover.approvedBy.phone],
    ['Email:', mop.cover.approvedBy.email],
  ];

  info.forEach((row, index) => {
    const rowNum = index + 4;
    sheet.getCell(`A${rowNum}`).value = row[0];
    sheet.getCell(`A${rowNum}`).font = { bold: row[0].endsWith(':') || row[0] === 'Prepared By:' || row[0] === 'Approved By:' };
    sheet.getCell(`B${rowNum}`).value = row[1];

    if (row[0] === 'Prepared By:' || row[0] === 'Approved By:') {
      sheet.getCell(`A${rowNum}`).font = { bold: true, size: 12 };
    }
  });
}

function createTeamListSheet(workbook: ExcelJS.Workbook, mop: MOPDocument): void {
  const sheet = workbook.addWorksheet('Team List');

  sheet.columns = [
    { header: 'Name', key: 'name', width: 25 },
    { header: 'Role', key: 'role', width: 25 },
    { header: 'Phone', key: 'phone', width: 25 },
    { header: 'Email', key: 'email', width: 35 },
    { header: 'Organization', key: 'organization', width: 30 },
  ];

  // Style header row
  const headerRow = sheet.getRow(1);
  headerRow.eachCell((cell) => {
    applyCellStyle(cell, HEADER_STYLE);
  });
  headerRow.height = 25;

  // Add data rows
  mop.teamList.forEach((member, index) => {
    const row = sheet.addRow({
      name: member.name,
      role: member.role,
      phone: member.phone,
      email: member.email,
      organization: member.organization,
    });

    row.eachCell((cell) => {
      applyCellStyle(cell, CELL_STYLE);
    });

    // Alternate row coloring
    if (index % 2 === 0) {
      row.eachCell((cell) => {
        cell.fill = {
          type: 'pattern',
          pattern: 'solid',
          fgColor: { argb: 'FFF2F2F2' },
        };
      });
    }
  });

  // Enable auto-filter
  sheet.autoFilter = {
    from: 'A1',
    to: `E${mop.teamList.length + 1}`,
  };
}

function createScopeSheet(workbook: ExcelJS.Workbook, mop: MOPDocument): void {
  const sheet = workbook.addWorksheet('Scope & Description');

  sheet.columns = [{ width: 100 }];

  // Title
  const titleCell = sheet.getCell('A1');
  titleCell.value = 'Project Scope and Description';
  titleCell.font = { bold: true, size: 14 };
  sheet.getRow(1).height = 25;

  // Blank row
  sheet.getRow(2).height = 10;

  // Content - split by paragraphs for better formatting
  const paragraphs = mop.scopeDescription.split('\n\n');
  let rowNum = 3;

  paragraphs.forEach((paragraph) => {
    const cell = sheet.getCell(`A${rowNum}`);
    cell.value = paragraph;
    cell.alignment = { wrapText: true, vertical: 'top' };

    // Calculate approximate row height based on content length
    const estimatedLines = Math.ceil(paragraph.length / 100);
    sheet.getRow(rowNum).height = Math.max(20, estimatedLines * 15);

    rowNum++;
    // Add spacing between paragraphs
    sheet.getRow(rowNum).height = 10;
    rowNum++;
  });
}

function createRiskSheet(workbook: ExcelJS.Workbook, mop: MOPDocument): void {
  const sheet = workbook.addWorksheet('Risk Assessment');

  sheet.columns = [
    { header: 'Risk ID', key: 'riskId', width: 10 },
    { header: 'Description', key: 'description', width: 40 },
    { header: 'Likelihood', key: 'likelihood', width: 12 },
    { header: 'Impact', key: 'impact', width: 12 },
    { header: 'Mitigation', key: 'mitigation', width: 50 },
    { header: 'Owner', key: 'owner', width: 20 },
    { header: 'Contact', key: 'ownerContact', width: 35 },
  ];

  // Style header row
  const headerRow = sheet.getRow(1);
  headerRow.eachCell((cell) => {
    applyCellStyle(cell, HEADER_STYLE);
  });
  headerRow.height = 25;

  // Add data rows
  mop.risks.forEach((risk, index) => {
    const row = sheet.addRow({
      riskId: risk.riskId,
      description: risk.description,
      likelihood: risk.likelihood,
      impact: risk.impact,
      mitigation: risk.mitigation,
      owner: risk.owner,
      ownerContact: risk.ownerContact,
    });

    row.eachCell((cell) => {
      applyCellStyle(cell, CELL_STYLE);
    });

    // Color-code likelihood and impact
    const likelihoodCell = row.getCell('likelihood');
    const impactCell = row.getCell('impact');

    const colorMap: Record<string, string> = {
      Low: 'FF92D050',
      Medium: 'FFFFEB9C',
      High: 'FFFF6B6B',
    };

    likelihoodCell.fill = {
      type: 'pattern',
      pattern: 'solid',
      fgColor: { argb: colorMap[risk.likelihood] },
    };

    impactCell.fill = {
      type: 'pattern',
      pattern: 'solid',
      fgColor: { argb: colorMap[risk.impact] },
    };

    // Set row height for wrapped text
    row.height = 40;
  });

  // Enable auto-filter
  sheet.autoFilter = {
    from: 'A1',
    to: `G${mop.risks.length + 1}`,
  };
}

function createNotesSheet(workbook: ExcelJS.Workbook, mop: MOPDocument): void {
  const sheet = workbook.addWorksheet('Notes & Comments');

  sheet.columns = [
    { header: 'Timestamp', key: 'timestamp', width: 20 },
    { header: 'Author', key: 'author', width: 20 },
    { header: 'Contact', key: 'authorContact', width: 35 },
    { header: 'Note', key: 'content', width: 80 },
  ];

  // Style header row
  const headerRow = sheet.getRow(1);
  headerRow.eachCell((cell) => {
    applyCellStyle(cell, HEADER_STYLE);
  });
  headerRow.height = 25;

  // Add data rows
  mop.notes.forEach((note, index) => {
    const row = sheet.addRow({
      timestamp: note.timestamp,
      author: note.author,
      authorContact: note.authorContact,
      content: note.content,
    });

    row.eachCell((cell) => {
      applyCellStyle(cell, CELL_STYLE);
    });

    // Alternate row coloring
    if (index % 2 === 0) {
      row.eachCell((cell) => {
        cell.fill = {
          type: 'pattern',
          pattern: 'solid',
          fgColor: { argb: 'FFF2F2F2' },
        };
      });
    }

    // Set row height for wrapped text
    row.height = 50;
  });
}

export async function writeMOP(mop: MOPDocument, outputDir: string, filename?: string): Promise<string> {
  const workbook = new ExcelJS.Workbook();

  workbook.creator = 'MOP Generator';
  workbook.created = new Date();
  workbook.modified = new Date();

  // Create all 5 sheets
  createCoverSheet(workbook, mop);
  createTeamListSheet(workbook, mop);
  createScopeSheet(workbook, mop);
  createRiskSheet(workbook, mop);
  createNotesSheet(workbook, mop);

  // Ensure output directory exists
  await mkdir(outputDir, { recursive: true });

  // Generate filename if not provided
  const outputFilename = filename || `MOP_${mop.cover.projectCode}_${Date.now()}.xlsx`;
  const outputPath = join(outputDir, outputFilename);

  await workbook.xlsx.writeFile(outputPath);

  return outputPath;
}

export async function writeMOPBatch(mops: MOPDocument[], outputDir: string): Promise<string[]> {
  const results: string[] = [];

  for (const mop of mops) {
    const path = await writeMOP(mop, outputDir);
    results.push(path);
  }

  return results;
}
