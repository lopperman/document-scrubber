#!/usr/bin/env node
/**
 * MCP Server for Document Scrubber
 *
 * Wraps the Python CLI (scrub command) to provide MCP tools for
 * scrubbing sensitive information from documents.
 */

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import { z } from 'zod';
import { spawn } from 'child_process';
import { readFile, access } from 'fs/promises';
import { resolve, dirname } from 'path';
import { constants } from 'fs';

// Get configuration from environment variables
const PROJECT_DIR = process.env.PROJECT_DIR || process.cwd();
const DATA_DIR = process.env.DATA_DIR || resolve(PROJECT_DIR, 'data');
const PYTHON_PATH = process.env.PYTHON_PATH || 'python';

// Data file paths
const MAPPINGS_FILE = resolve(DATA_DIR, 'mappings.json');
const DOCUMENTS_FILE = resolve(DATA_DIR, 'documents.json');

// Tool input schemas
const ScrubDocumentSchema = z.object({
  path: z.string().describe('Path to file or directory to scrub'),
  output: z.string().optional().describe('Output directory (default: creates scrubbed/ folder)'),
  dryRun: z.boolean().optional().describe('Preview changes without writing files'),
  exclude: z.array(z.string()).optional().describe('Company/org names to exclude from scrubbing'),
});

const ScrubStatusSchema = z.object({
  path: z.string().describe('Path to file to check status for'),
});

const DictionarySearchSchema = z.object({
  query: z.string().describe('Search query (matches in original or scrubbed values)'),
});

const DictionaryListSchema = z.object({
  limit: z.number().optional().describe('Maximum number of entries to return (default: 50)'),
  offset: z.number().optional().describe('Starting offset (default: 0)'),
});

// Helper to read JSON files safely
async function readJsonFile<T>(filePath: string): Promise<T | null> {
  try {
    await access(filePath, constants.R_OK);
    const content = await readFile(filePath, 'utf-8');
    return JSON.parse(content) as T;
  } catch {
    return null;
  }
}

// Helper to run the scrub CLI command
function runScrubCommand(args: string[]): Promise<{ stdout: string; stderr: string; code: number }> {
  return new Promise((promiseResolve) => {
    const pythonPath = resolve(PROJECT_DIR, 'src');
    const proc = spawn(PYTHON_PATH, ['-m', 'doc_scrubber.cli', ...args], {
      cwd: PROJECT_DIR,
      env: {
        ...process.env,
        PYTHONPATH: pythonPath,
        // Disable Rich formatting for cleaner output
        NO_COLOR: '1',
        TERM: 'dumb',
      },
    });

    let stdout = '';
    let stderr = '';

    proc.stdout.on('data', (data: Buffer) => {
      stdout += data.toString();
    });

    proc.stderr.on('data', (data: Buffer) => {
      stderr += data.toString();
    });

    proc.on('close', (code: number | null) => {
      promiseResolve({ stdout, stderr, code: code ?? 1 });
    });

    proc.on('error', (err: Error) => {
      promiseResolve({ stdout, stderr: err.message, code: 1 });
    });
  });
}

// Create the MCP server
const server = new Server(
  {
    name: 'document-scrubber',
    version: '1.0.0',
  },
  {
    capabilities: {
      tools: {},
    },
  }
);

// Handle tool listing
server.setRequestHandler(ListToolsRequestSchema, async () => {
  return {
    tools: [
      {
        name: 'scrub_document',
        description: `Scrub sensitive information from documents using local AI (Ollama + llama3.2).

Detects and replaces:
- People names
- Company/organization names
- Addresses
- Other sensitive information

The scrubbing process can take time depending on document size and Ollama performance.

Returns:
- files_processed: Number of files processed
- total_replacements: Total sensitive items replaced
- output_directory: Where scrubbed files were saved
- errors: Any errors encountered`,
        inputSchema: {
          type: 'object',
          properties: {
            path: {
              type: 'string',
              description: 'Path to file or directory to scrub',
            },
            output: {
              type: 'string',
              description: 'Output directory (default: creates scrubbed/ folder next to source)',
            },
            dryRun: {
              type: 'boolean',
              description: 'Preview changes without writing files (shows proposed mappings)',
            },
            exclude: {
              type: 'array',
              items: { type: 'string' },
              description: 'Company/org names to exclude from scrubbing',
            },
          },
          required: ['path'],
        },
      },
      {
        name: 'scrub_status',
        description: `Check if a file has been scrubbed and get its processing status.

Returns:
- processed: Whether the file has been scrubbed
- status: Processing status (e.g., "scrubbed")
- type: Document type (docx, xlsx, pdf, etc.)
- scrubbed_at: Timestamp when processed
- output_path: Path to the scrubbed output file`,
        inputSchema: {
          type: 'object',
          properties: {
            path: {
              type: 'string',
              description: 'Path to file to check status for',
            },
          },
          required: ['path'],
        },
      },
      {
        name: 'dictionary_search',
        description: `Search the mapping dictionary for entries matching a query.

The dictionary contains original→scrubbed value mappings. Search matches against both original and scrubbed values (case-insensitive).

Returns:
- results: Array of { original, scrubbed } pairs matching the query
- count: Number of matches found`,
        inputSchema: {
          type: 'object',
          properties: {
            query: {
              type: 'string',
              description: 'Search query (matches in original or scrubbed values)',
            },
          },
          required: ['query'],
        },
      },
      {
        name: 'dictionary_list',
        description: `List all mappings in the scrubbing dictionary.

The dictionary maps original sensitive values to their scrubbed replacements.

Returns:
- mappings: Array of { original, scrubbed } pairs
- total: Total number of mappings in dictionary
- showing: Range of entries being displayed`,
        inputSchema: {
          type: 'object',
          properties: {
            limit: {
              type: 'number',
              description: 'Maximum number of entries to return (default: 50)',
            },
            offset: {
              type: 'number',
              description: 'Starting offset (default: 0)',
            },
          },
        },
      },
    ],
  };
});

// Handle tool execution
server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name } = request.params;

  try {
    switch (name) {
      case 'scrub_document': {
        const parsed = ScrubDocumentSchema.safeParse(request.params.arguments);
        if (!parsed.success) {
          throw new Error(`Invalid arguments: ${parsed.error.message}`);
        }

        const { path, output, dryRun, exclude } = parsed.data;

        // Build command arguments
        const args = ['process', path];
        if (output) {
          args.push('--output', output);
        }
        if (dryRun) {
          args.push('--dry-run');
        }
        if (exclude && exclude.length > 0) {
          for (const ex of exclude) {
            args.push('--exclude', ex);
          }
        }

        const result = await runScrubCommand(args);

        // Parse the output to extract structured information
        const output_text = result.stdout + (result.stderr ? `\n${result.stderr}` : '');

        // Try to extract key information from output
        const filesMatch = output_text.match(/Found \[?bold\]?(\d+)/);
        const replacementsMatch = output_text.match(/Total replacements:\]?\s*(\d+)/);
        const outputDirMatch = output_text.match(/Output directory:.*?(\S+)$/m);

        const structuredResult = {
          success: result.code === 0,
          files_processed: filesMatch ? parseInt(filesMatch[1]) : 0,
          total_replacements: replacementsMatch ? parseInt(replacementsMatch[1]) : 0,
          output_directory: outputDirMatch ? outputDirMatch[1] : output || 'scrubbed/',
          dry_run: dryRun || false,
          raw_output: output_text,
        };

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(structuredResult, null, 2),
            },
          ],
          isError: result.code !== 0,
        };
      }

      case 'scrub_status': {
        const parsed = ScrubStatusSchema.safeParse(request.params.arguments);
        if (!parsed.success) {
          throw new Error(`Invalid arguments: ${parsed.error.message}`);
        }

        const { path: filePath } = parsed.data;
        const absolutePath = resolve(filePath);

        // Read documents tracking file directly
        const documents = await readJsonFile<Record<string, {
          output_path: string;
          scrubbed_at: string;
          type: string;
          status: string;
        }>>(DOCUMENTS_FILE);

        if (!documents) {
          return {
            content: [
              {
                type: 'text',
                text: JSON.stringify({
                  processed: false,
                  message: 'No processing history found (documents.json not found)',
                }, null, 2),
              },
            ],
          };
        }

        const info = documents[absolutePath];

        if (info) {
          return {
            content: [
              {
                type: 'text',
                text: JSON.stringify({
                  processed: true,
                  status: info.status,
                  type: info.type,
                  scrubbed_at: info.scrubbed_at,
                  output_path: info.output_path,
                }, null, 2),
              },
            ],
          };
        } else {
          return {
            content: [
              {
                type: 'text',
                text: JSON.stringify({
                  processed: false,
                  message: 'File has not been processed',
                }, null, 2),
              },
            ],
          };
        }
      }

      case 'dictionary_search': {
        const parsed = DictionarySearchSchema.safeParse(request.params.arguments);
        if (!parsed.success) {
          throw new Error(`Invalid arguments: ${parsed.error.message}`);
        }

        const { query } = parsed.data;
        const queryLower = query.toLowerCase();

        // Read mappings file directly
        const mappings = await readJsonFile<Record<string, string>>(MAPPINGS_FILE);

        if (!mappings) {
          return {
            content: [
              {
                type: 'text',
                text: JSON.stringify({
                  results: [],
                  count: 0,
                  message: 'No mappings found (mappings.json not found)',
                }, null, 2),
              },
            ],
          };
        }

        // Search for matches
        const results: { original: string; scrubbed: string }[] = [];
        for (const [original, scrubbed] of Object.entries(mappings)) {
          if (original.toLowerCase().includes(queryLower) ||
              scrubbed.toLowerCase().includes(queryLower)) {
            results.push({ original, scrubbed });
          }
        }

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                results,
                count: results.length,
              }, null, 2),
            },
          ],
        };
      }

      case 'dictionary_list': {
        const parsed = DictionaryListSchema.safeParse(request.params.arguments);
        if (!parsed.success) {
          throw new Error(`Invalid arguments: ${parsed.error.message}`);
        }

        const { limit = 50, offset = 0 } = parsed.data;

        // Read mappings file directly
        const mappings = await readJsonFile<Record<string, string>>(MAPPINGS_FILE);

        if (!mappings) {
          return {
            content: [
              {
                type: 'text',
                text: JSON.stringify({
                  mappings: [],
                  total: 0,
                  showing: '0-0',
                  message: 'No mappings found (mappings.json not found)',
                }, null, 2),
              },
            ],
          };
        }

        const entries = Object.entries(mappings);
        const total = entries.length;
        const sliced = entries.slice(offset, offset + limit);

        const result = {
          mappings: sliced.map(([original, scrubbed]) => ({ original, scrubbed })),
          total,
          showing: `${offset + 1}-${Math.min(offset + limit, total)} of ${total}`,
        };

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(result, null, 2),
            },
          ],
        };
      }

      default:
        throw new Error(`Unknown tool: ${name}`);
    }
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error);
    return {
      content: [
        {
          type: 'text',
          text: JSON.stringify({ error: errorMessage }, null, 2),
        },
      ],
      isError: true,
    };
  }
});

// Start the server
async function main() {
  console.error(`Document Scrubber MCP server starting...`);
  console.error(`Project directory: ${PROJECT_DIR}`);
  console.error(`Data directory: ${DATA_DIR}`);

  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error('Document Scrubber MCP server running on stdio');
}

main().catch((error) => {
  console.error('Fatal error:', error);
  process.exit(1);
});
