/**
 * VM Sandbox for executing code with access to data/mop/excel APIs
 */

import vm from 'vm';
import {
  loadPool,
  getRandomPeople,
  getRandomCustomers,
  getRandomOrganizations,
} from '../data/index.js';
import {
  generateMOP,
  generateMOPBatch,
  writeMOP,
  writeMOPBatch,
} from '../excel/index.js';
import type { MOPDocument, MOPGenerateOptions } from '../excel/types.js';

export interface SandboxConfig {
  testDataDir: string;
  outputDir: string;
}

export interface SandboxResult {
  success: boolean;
  output: string;
  error?: string;
}

/**
 * Create the sandbox API object that will be exposed to executed code
 */
function createSandboxAPI(config: SandboxConfig) {
  const logs: string[] = [];

  const data = {
    loadPool: async () => {
      await loadPool(config.testDataDir);
      return { message: 'Data pool loaded successfully' };
    },
    getRandomPeople: (count: number) => getRandomPeople(count),
    getRandomCustomers: (count: number) => getRandomCustomers(count),
    getRandomOrganizations: (count: number) => getRandomOrganizations(count),
  };

  const mop = {
    generate: (options?: MOPGenerateOptions): MOPDocument => generateMOP(options),
    generateBatch: (count: number, options?: MOPGenerateOptions): MOPDocument[] =>
      generateMOPBatch(count, options),
  };

  const excel = {
    write: async (mopDoc: MOPDocument, filename?: string): Promise<string> => {
      return writeMOP(mopDoc, config.outputDir, filename);
    },
    writeBatch: async (mops: MOPDocument[]): Promise<string[]> => {
      return writeMOPBatch(mops, config.outputDir);
    },
  };

  const console = {
    log: (...args: unknown[]) => {
      logs.push(args.map(a => typeof a === 'object' ? JSON.stringify(a, null, 2) : String(a)).join(' '));
    },
    error: (...args: unknown[]) => {
      logs.push(`ERROR: ${args.map(a => typeof a === 'object' ? JSON.stringify(a, null, 2) : String(a)).join(' ')}`);
    },
    warn: (...args: unknown[]) => {
      logs.push(`WARN: ${args.map(a => typeof a === 'object' ? JSON.stringify(a, null, 2) : String(a)).join(' ')}`);
    },
  };

  return {
    api: { data, mop, excel, console },
    getLogs: () => logs,
  };
}

/**
 * Execute code in a sandboxed environment with access to data/mop/excel APIs
 */
export async function executeInSandbox(
  code: string,
  config: SandboxConfig
): Promise<SandboxResult> {
  const { api, getLogs } = createSandboxAPI(config);

  // Create the sandbox context with the API
  const sandbox = vm.createContext({
    data: api.data,
    mop: api.mop,
    excel: api.excel,
    console: api.console,
    // Also provide some standard utilities
    JSON,
    Array,
    Object,
    String,
    Number,
    Boolean,
    Date,
    Math,
    Promise,
    setTimeout: (fn: () => void, ms: number) => setTimeout(fn, Math.min(ms, 30000)),
  });

  try {
    // Wrap the code in an async IIFE to support top-level await
    const wrappedCode = `
      (async () => {
        ${code}
      })()
    `;

    const script = new vm.Script(wrappedCode, {
      filename: 'sandbox.js',
    });

    // Execute the script and wait for the promise to resolve
    const result = await script.runInContext(sandbox, {
      timeout: 300000, // 5 minute execution timeout
    });

    const logs = getLogs();

    // If there's a return value and no console output, stringify the result
    let output = logs.join('\n');
    if (result !== undefined && logs.length === 0) {
      output = typeof result === 'object' ? JSON.stringify(result, null, 2) : String(result);
    }

    return {
      success: true,
      output: output || 'Code executed successfully (no output)',
    };
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error);
    const logs = getLogs();

    return {
      success: false,
      output: logs.length > 0 ? logs.join('\n') : '',
      error: errorMessage,
    };
  }
}
