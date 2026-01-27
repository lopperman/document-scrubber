/**
 * MOP document generation templates with embedded PII
 */

import type { Person, Customer, Organization } from '../data/types.js';
import {
  DEFAULT_MOP_OPTIONS,
  type MOPDocument,
  type MOPGenerateOptions,
  type TeamMember,
  type RiskItem,
  type TimestampedNote,
  type CoverInfo,
} from './types.js';
import {
  getRandomPeople,
  getRandomCustomers,
  getRandomOrganizations,
  getRandomElement,
  randomInt,
} from '../data/index.js';

const PROJECT_PREFIXES = [
  'Infrastructure', 'Network', 'Cloud', 'Security', 'Data Center',
  'Migration', 'Upgrade', 'Deployment', 'Integration', 'Maintenance',
];

const PROJECT_SUFFIXES = [
  'Modernization', 'Transformation', 'Implementation', 'Rollout',
  'Enhancement', 'Optimization', 'Consolidation', 'Expansion',
];

const ROLES = [
  'Project Manager', 'Technical Lead', 'Network Engineer', 'Security Analyst',
  'Systems Administrator', 'Database Administrator', 'DevOps Engineer',
  'Quality Assurance', 'Business Analyst', 'Solutions Architect',
  'Change Manager', 'Operations Lead', 'Support Engineer', 'Vendor Representative',
  'Stakeholder Representative', 'Compliance Officer', 'Risk Manager',
];

const RISK_DESCRIPTIONS = [
  'Service outage during maintenance window',
  'Data migration errors affecting production systems',
  'Network connectivity issues during cutover',
  'Vendor delays in delivering critical components',
  'Resource availability conflicts with other projects',
  'Security vulnerabilities discovered during implementation',
  'Integration failures with legacy systems',
  'Performance degradation after deployment',
  'Rollback complexity if issues arise',
  'Compliance requirements not fully addressed',
  'Insufficient testing coverage',
  'Communication breakdown between teams',
  'Unexpected hardware failures',
  'Configuration drift from baseline',
  'Capacity limitations during peak load',
];

function generateProjectCode(): string {
  const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
  const prefix = Array.from({ length: 3 }, () => letters[randomInt(0, 25)]).join('');
  const number = randomInt(1000, 9999);
  return `${prefix}-${number}`;
}

function generateProjectTitle(orgs: Organization[]): string {
  const prefix = getRandomElement(PROJECT_PREFIXES);
  const suffix = getRandomElement(PROJECT_SUFFIXES);
  const org = getRandomElement(orgs);
  return `${org.name} ${prefix} ${suffix} Project`;
}

function formatDate(daysOffset: number = 0): string {
  const date = new Date();
  date.setDate(date.getDate() + daysOffset);
  return date.toISOString().split('T')[0];
}

function formatTimestamp(daysOffset: number = 0, hoursOffset: number = 0): string {
  const date = new Date();
  date.setDate(date.getDate() + daysOffset);
  date.setHours(date.getHours() + hoursOffset);
  return date.toISOString().replace('T', ' ').substring(0, 19);
}

function personToTeamMember(person: Person, org: Organization): TeamMember {
  return {
    name: `${person.firstName} ${person.lastName}`,
    role: getRandomElement(ROLES),
    phone: person.phone,
    email: person.email,
    organization: org.name,
  };
}

function customerToTeamMember(customer: Customer): TeamMember {
  return {
    name: `${customer.firstName} ${customer.lastName}`,
    role: getRandomElement(ROLES),
    phone: customer.phone1,
    email: customer.email,
    organization: customer.company,
  };
}

function generateScopeDescription(team: TeamMember[], orgs: Organization[]): string {
  const paragraphs: string[] = [];
  const primaryOrg = getRandomElement(orgs);
  const secondaryOrg = getRandomElement(orgs.filter(o => o !== primaryOrg) || orgs);
  const lead = team[0];
  const contacts = team.slice(1, 4);

  paragraphs.push(
    `This Method of Procedure (MOP) document outlines the implementation steps for the ${primaryOrg.name} ` +
    `infrastructure project. The project involves collaboration between ${primaryOrg.name} and ${secondaryOrg.name}, ` +
    `with overall project coordination managed by ${lead.name} (${lead.email}, ${lead.phone}).`
  );

  paragraphs.push(
    `The primary objective is to ${primaryOrg.description.toLowerCase()} while ensuring minimal disruption ` +
    `to ongoing operations. This initiative was approved on ${formatDate(-30)} following extensive planning ` +
    `sessions with key stakeholders from both organizations.`
  );

  const technicalLead = contacts[0];
  const backupContact = contacts[1];
  paragraphs.push(
    `Technical implementation will be led by ${technicalLead.name} from ${technicalLead.organization}. ` +
    `${technicalLead.name} can be reached at ${technicalLead.email} or by phone at ${technicalLead.phone}. ` +
    `In case of unavailability, please contact ${backupContact.name} (${backupContact.phone}) as the backup ` +
    `technical contact.`
  );

  paragraphs.push(
    `The project scope includes assessment of current infrastructure, design of target architecture, ` +
    `development of migration procedures, testing and validation, and production cutover. All work will ` +
    `be performed in accordance with ${primaryOrg.name}'s change management policies and ${secondaryOrg.name}'s ` +
    `vendor guidelines.`
  );

  const escalationContact = contacts[2] || contacts[0];
  paragraphs.push(
    `For escalation purposes, issues should be reported through the standard incident management process. ` +
    `Critical escalations can be directed to ${escalationContact.name} at ${escalationContact.organization} ` +
    `via email (${escalationContact.email}) or phone (${escalationContact.phone}). The escalation matrix ` +
    `is maintained by the project management office and updated weekly.`
  );

  paragraphs.push(
    `Success criteria for this project include: zero unplanned outages during implementation, ` +
    `all data migrated with 100% integrity verification, performance metrics meeting or exceeding baseline, ` +
    `and full documentation of the as-built configuration. Post-implementation review will be conducted ` +
    `within two weeks of go-live, with findings presented to the steering committee by ${lead.name}.`
  );

  return paragraphs.join('\n\n');
}

function generateRisk(team: TeamMember[], index: number): RiskItem {
  const owner = getRandomElement(team);
  const description = getRandomElement(RISK_DESCRIPTIONS);
  const likelihood = getRandomElement(['Low', 'Medium', 'High'] as const);
  const impact = getRandomElement(['Low', 'Medium', 'High'] as const);

  const mitigations = [
    `${owner.name} will coordinate with ${owner.organization} to implement preventive controls. ` +
    `Contact ${owner.name} at ${owner.phone} for status updates.`,
    `Weekly risk review meetings led by ${owner.name} (${owner.email}). Escalate immediately if risk materializes.`,
    `Contingency plan documented and tested. ${owner.name} from ${owner.organization} is the designated responder.`,
    `Monitoring alerts configured to notify ${owner.name} at ${owner.email} and ${owner.phone} if thresholds exceeded.`,
  ];

  return {
    riskId: `R-${String(index + 1).padStart(3, '0')}`,
    description,
    likelihood,
    impact,
    mitigation: getRandomElement(mitigations),
    owner: owner.name,
    ownerContact: `${owner.email} / ${owner.phone}`,
  };
}

function generateNote(team: TeamMember[], dayOffset: number): TimestampedNote {
  const author = getRandomElement(team);
  const mentions = team.filter(t => t !== author).slice(0, randomInt(1, 3));

  const templates = [
    () => `Reviewed implementation plan with ${mentions.map(m => m.name).join(', ')}. ` +
      `${mentions[0]?.name || 'Team'} confirmed resource availability for the scheduled maintenance window. ` +
      `Follow-up meeting scheduled for next week. Contact ${author.name} at ${author.phone} for details.`,
    () => `Completed vendor coordination call. ${mentions[0]?.name || 'Vendor rep'} from ` +
      `${mentions[0]?.organization || 'vendor'} confirmed delivery timeline. ` +
      `Technical specifications shared via email to ${mentions.map(m => m.email).join(', ')}.`,
    () => `Risk assessment update: Identified new dependency on ${mentions[0]?.organization || 'external system'}. ` +
      `${author.name} coordinating with ${mentions[0]?.name || 'stakeholder'} (${mentions[0]?.phone || 'TBD'}) ` +
      `to assess impact and develop mitigation strategy.`,
    () => `Testing checkpoint: ${mentions[0]?.name || 'QA team'} completed validation of Phase 1 deliverables. ` +
      `${mentions.length > 1 ? mentions[1].name : author.name} reviewing results. ` +
      `Issues to be reported to ${author.email}.`,
    () => `Stakeholder briefing completed. ${mentions.map(m => `${m.name} (${m.organization})`).join(', ')} ` +
      `provided sign-off on the revised timeline. Next status update due ${formatDate(dayOffset + 7)}.`,
  ];

  return {
    timestamp: formatTimestamp(dayOffset, randomInt(8, 18)),
    author: author.name,
    authorContact: `${author.email} / ${author.phone}`,
    content: getRandomElement(templates)(),
  };
}

export function generateMOP(options: MOPGenerateOptions = {}): MOPDocument {
  const opts = { ...DEFAULT_MOP_OPTIONS, ...options };
  const teamSize = randomInt(opts.teamSize.min, opts.teamSize.max);
  const riskCount = randomInt(opts.riskCount.min, opts.riskCount.max);
  const noteCount = randomInt(opts.noteCount.min, opts.noteCount.max);

  // Get random data
  const people = getRandomPeople(Math.ceil(teamSize * 0.6));
  const customers = getRandomCustomers(Math.ceil(teamSize * 0.4));
  const organizations = getRandomOrganizations(10);

  // Build team list
  const team: TeamMember[] = [
    ...people.map(p => personToTeamMember(p, getRandomElement(organizations))),
    ...customers.map(c => customerToTeamMember(c)),
  ].slice(0, teamSize);

  // Generate cover info
  const preparedBy = team[0];
  const approvedBy = team[1] || team[0];
  const cover: CoverInfo = {
    title: generateProjectTitle(organizations),
    projectCode: generateProjectCode(),
    preparedBy: {
      name: preparedBy.name,
      phone: preparedBy.phone,
      email: preparedBy.email,
    },
    approvedBy: {
      name: approvedBy.name,
      phone: approvedBy.phone,
      email: approvedBy.email,
    },
    date: formatDate(),
    version: `${randomInt(1, 3)}.${randomInt(0, 9)}`,
  };

  // Generate scope description
  const scopeDescription = generateScopeDescription(team, organizations);

  // Generate risks
  const risks: RiskItem[] = Array.from({ length: riskCount }, (_, i) => generateRisk(team, i));

  // Generate notes
  const notes: TimestampedNote[] = Array.from({ length: noteCount }, (_, i) =>
    generateNote(team, -noteCount + i)
  );

  return {
    cover,
    teamList: team,
    scopeDescription,
    risks,
    notes,
  };
}

export function generateMOPBatch(count: number, options: MOPGenerateOptions = {}): MOPDocument[] {
  return Array.from({ length: count }, () => generateMOP(options));
}
