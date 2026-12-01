// plumber: one source, generated copies. Every per-agent rule file used to be
// hand-edited and they drifted. Edit skills/plumber/SKILL.md or commands/*.md,
// then run `node scripts/sync.mjs`. CI runs it with --check.

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8');
const split = (text) => text.match(/^---\n([\s\S]*?)\n---\n\n?([\s\S]*)$/).slice(1);

const skill = read('skills/plumber/SKILL.md');
const [, rules] = split(skill);
const meta = 'homepage: https://github.com/akshatnerella/plumber\nlicense: MIT';

const outputs = {
  '.cursor/rules/plumber.mdc':
    '---\ndescription: Plumber, root cause first. Always fix the pipe, not the floor.\nglobs:\nalwaysApply: true\n---\n\n' + rules,
  '.kiro/steering/plumber.md': '---\ntitle: Plumber, root cause first\ninclusion: always\n---\n\n' + rules,
  '.windsurf/rules/plumber.md': rules,
  '.clinerules/plumber.md': rules,
  '.agents/rules/plumber.md': rules,
  '.github/copilot-instructions.md': rules,
  'AGENTS.md': rules + '\n(Yes, this file also applies to agents working on the plumber repo itself. Especially to them.)\n',
  '.openclaw/skills/plumber/SKILL.md': skill,
};

for (const file of fs.readdirSync(path.join(root, 'commands')).sort()) {
  const name = path.basename(file, '.md');
  const [front, body] = split(read(`commands/${file}`));
  const description = front.match(/description:\s*(.+)/)[1].trim();
  outputs[`.openclaw/skills/${name}/SKILL.md`] = `---\nname: ${name}\ndescription: "${description}"\n${meta}\n---\n\n${body}`;
}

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
