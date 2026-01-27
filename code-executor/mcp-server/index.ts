#!/usr/bin/env node
/**
 * MCP Server for MOP Generator
 *
 * Provides an execute_code tool that allows running code in a sandboxed
 * environment with access to test data and MOP generation APIs.
 */

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import { z } from 'zod';
import { resolve } from 'path';
import { executeInSandbox } from '../executor/index.js';
import { loadPool } from '../data/index.js';

// Get configuration from environment variables
const TEST_DATA_DIR = process.env.TEST_DATA_DIR || 'TestData';
const OUTPUT_DIR = process.env.OUTPUT_DIR || 'TestData/GeneratedFiles';

// Resolve paths relative to current working directory
const testDataPath = resolve(process.cwd(), TEST_DATA_DIR);
const outputPath = resolve(process.cwd(), OUTPUT_DIR);

const ExecuteCodeSchema = z.object({
  code: z.string().describe('JavaScript/TypeScript code to execute'),
});

// Create the MCP server
const server = new Server(
  {
    name: 'mop-generator',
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
        name: 'execute_code',
        description: `Execute JavaScript code with access to MOP generation APIs.

Available APIs:

**data** - Load and access test data from CSVs
- data.loadPool() - Load all CSV data (call first)
- data.getRandomPeople(count) - Get random people
- data.getRandomCustomers(count) - Get random customers
- data.getRandomOrganizations(count) - Get random organizations

**mop** - Generate MOP documents
- mop.generate(options?) - Generate a single MOP document
- mop.generateBatch(count, options?) - Generate multiple MOPs
  Options: { teamSize: {min, max}, riskCount: {min, max}, noteCount: {min, max} }

**excel** - Write MOP documents to Excel files
- excel.write(mop, filename?) - Write single MOP to Excel (returns file path)
- excel.writeBatch(mops) - Write multiple MOPs to Excel files (returns array of paths)

**console** - Output logging
- console.log(...args) - Log output
- console.error(...args) - Log errors

Example usage:
\`\`\`javascript
await data.loadPool();
const mops = mop.generateBatch(5, { teamSize: { min: 15, max: 30 } });
const files = await excel.writeBatch(mops);
console.log(\`Generated \${files.length} MOP files:\`);
files.forEach(f => console.log(f));
\`\`\`

Output directory: ${outputPath}`,
        inputSchema: {
          type: 'object',
          properties: {
            code: {
              type: 'string',
              description: 'JavaScript code to execute with access to data/mop/excel APIs',
            },
          },
          required: ['code'],
        },
      },
    ],
  };
});

// Handle tool execution
server.setRequestHandler(CallToolRequestSchema, async (request) => {
  if (request.params.name !== 'execute_code') {
    throw new Error(`Unknown tool: ${request.params.name}`);
  }

  const parsed = ExecuteCodeSchema.safeParse(request.params.arguments);
  if (!parsed.success) {
    throw new Error(`Invalid arguments: ${parsed.error.message}`);
  }

  const { code } = parsed.data;

  const result = await executeInSandbox(code, {
    testDataDir: testDataPath,
    outputDir: outputPath,
  });

  if (result.success) {
    return {
      content: [
        {
          type: 'text',
          text: result.output,
        },
      ],
    };
  } else {
    return {
      content: [
        {
          type: 'text',
          text: result.output ? `Output:\n${result.output}\n\nError: ${result.error}` : `Error: ${result.error}`,
        },
      ],
      isError: true,
    };
  }
});

// Start the server
async function main() {
  // Pre-load the data pool on startup for faster first execution
  try {
    console.error(`Loading data pool from: ${testDataPath}`);
    await loadPool(testDataPath);
    console.error('Data pool loaded successfully');
  } catch (error) {
    console.error(`Warning: Could not pre-load data pool: ${error}`);
    console.error('Data will be loaded on first execute_code call');
  }

  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error('MOP Generator MCP server running on stdio');
}

main().catch((error) => {
  console.error('Fatal error:', error);
  process.exit(1);
});
