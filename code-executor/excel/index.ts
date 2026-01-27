/**
 * Excel module exports
 */

export type {
  MOPDocument,
  MOPGenerateOptions,
  TeamMember,
  RiskItem,
  TimestampedNote,
  CoverInfo,
} from './types.js';

export { DEFAULT_MOP_OPTIONS } from './types.js';
export { generateMOP, generateMOPBatch } from './mop-template.js';
export { writeMOP, writeMOPBatch } from './excel-writer.js';
