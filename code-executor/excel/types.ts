/**
 * Type definitions for MOP (Method of Procedure) documents
 */

export interface TeamMember {
  name: string;
  role: string;
  phone: string;
  email: string;
  organization: string;
}

export interface RiskItem {
  riskId: string;
  description: string;
  likelihood: 'Low' | 'Medium' | 'High';
  impact: 'Low' | 'Medium' | 'High';
  mitigation: string;
  owner: string;
  ownerContact: string;
}

export interface TimestampedNote {
  timestamp: string;
  author: string;
  authorContact: string;
  content: string;
}

export interface CoverInfo {
  title: string;
  projectCode: string;
  preparedBy: {
    name: string;
    phone: string;
    email: string;
  };
  approvedBy: {
    name: string;
    phone: string;
    email: string;
  };
  date: string;
  version: string;
}

export interface MOPDocument {
  cover: CoverInfo;
  teamList: TeamMember[];
  scopeDescription: string;
  risks: RiskItem[];
  notes: TimestampedNote[];
}

export interface MOPGenerateOptions {
  teamSize?: { min: number; max: number };
  riskCount?: { min: number; max: number };
  noteCount?: { min: number; max: number };
}

export const DEFAULT_MOP_OPTIONS: Required<MOPGenerateOptions> = {
  teamSize: { min: 10, max: 50 },
  riskCount: { min: 5, max: 15 },
  noteCount: { min: 3, max: 10 },
};
