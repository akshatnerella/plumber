// plumber — OpenCode plugin.
//
// Adds the plumber ruleset to every chat's system prompt and registers /plumber,
// which runs one request through plumber's fix / review / audit workflow.
//
// OpenCode loads this as a server plugin — add it to your opencode.json:
//   { "plugin": ["@akshatnerella/plumber"] }

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'src');
const RULES = fs.readFileSync(path.join(src, 'rules.md'), 'utf8').trim();
const REQUEST = fs.readFileSync(path.join(src, 'request.md'), 'utf8').trim();

// plumber: intensity is a word in the request (/plumber lite …), so there is no mode state to persist.
export default async () => ({
  config: async (config) => {
    config.command ??= {};
    config.command.plumber = {
      description: 'Root cause first: fix, review or audit (lite | ultra | go | review | audit)',
      template: `${REQUEST}\n\n${RULES}`,
    };
  },

  'experimental.chat.system.transform': async (_input, output) => {
    output.system.push(RULES);
  },
});
