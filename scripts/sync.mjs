// plumber: one source, generated copies. Edit src/rules.md (the ruleset) or src/request.md
// (how a /plumber run handles one request), then run `node scripts/sync.mjs`. CI runs --check.

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8');

const rules = read('src/rules.md');
const request = read('src/request.md');
const description =
  'Root cause first. Hand plumber a bug or task: it finds the real cause with evidence, fixes it at the source, removes the patches, and reviews its own diff. Also: review, audit, unpatch (clean up the bandages left in a repo history).';
const meta = 'homepage: https://github.com/akshatnerella/plumber\nlicense: MIT';
const skillBody = `${request}\n${rules}`;

const outputs = {
  // Claude Code: runs as its own subagent (context: fork), only when the user calls it.
  'skills/plumber/SKILL.md':
    `---\nname: plumber\ndescription: "${description}"\nargument-hint: "[lite|ultra|go|review|audit|unpatch] <task>"\n` +
    `context: fork\ndisable-model-invocation: true\n${meta}\n---\n\n${skillBody}`,
  '.openclaw/skills/plumber/SKILL.md': `---\nname: plumber\ndescription: "${description}"\n${meta}\n---\n\n${skillBody}`,
  '.cursor/rules/plumber.mdc':
    '---\ndescription: Plumber, root cause first. Always fix the pipe, not the floor.\nglobs:\nalwaysApply: true\n---\n\n' + rules,
  '.kiro/steering/plumber.md': '---\ntitle: Plumber, root cause first\ninclusion: always\n---\n\n' + rules,
  '.windsurf/rules/plumber.md': rules,
  '.clinerules/plumber.md': rules,
  '.agents/rules/plumber.md': rules,
  '.github/copilot-instructions.md': rules,
  'AGENTS.md': rules + '\n(Yes, this file also applies to agents working on the plumber repo itself. Especially to them.)\n',
};

const check = process.argv.includes('--check');
const stale = Object.entries(outputs).filter(([p, text]) => {
  const full = path.join(root, p);
  return !fs.existsSync(full) || fs.readFileSync(full, 'utf8') !== text;
});

if (check) {
  for (const [p] of stale) console.error(`out of sync: ${p}`);
  if (stale.length) console.error('Run `node scripts/sync.mjs` and commit the result.');
  process.exit(stale.length ? 1 : 0);
}

for (const [p, text] of stale) {
  fs.mkdirSync(path.dirname(path.join(root, p)), { recursive: true });
  fs.writeFileSync(path.join(root, p), text);
  console.log(`wrote ${p}`);
}
