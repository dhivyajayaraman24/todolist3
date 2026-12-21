import fs from 'node:fs';
import path from 'node:path';

type SeedFile = {
  cases: Record<string, unknown>;
  scenarios: Record<string, string[]>;
};

const seedPath = path.resolve(
  __dirname,
  '..',
  'fixtures',
  'feat-000-buildiq-preview-foundation.seed.json',
);

export function recordsForCriterion(facId: string): unknown[] {
  const seedFile = JSON.parse(
    fs.readFileSync(seedPath, 'utf8'),
  ) as SeedFile;
  const caseIds = seedFile.scenarios[facId];

  if (!caseIds) {
    throw new Error(`No seed scenario map found for ${facId}.`);
  }

  return caseIds.map((caseId) => {
    const record = seedFile.cases[caseId];
    if (!record) {
      throw new Error(`Seed case ${caseId} referenced by ${facId} is missing.`);
    }

    return record;
  });
}
