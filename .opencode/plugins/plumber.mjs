// plumber — OpenCode plugin.
//
// Injects the plumber ruleset into every chat's system prompt at the active
// intensity, persists /plumber mode switches, and registers slash commands.
//
// OpenCode loads this as a server plugin — add it to your opencode.json:
//   { "plugin": ["@akshatnerella/plumber"] }

import fs from 'fs';
import os from 'os';
import path from 'path';
import { fileURLToPath } from 'url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const MODES = ['lite', 'full', 'ultra', 'off'];
const FRONTMATTER = /^---\r?\n([\s\S]*?)\r?\n---\r?\n([\s\S]*)$/;

// plumber: read the shared SKILL.md instead of keeping a separate copy per mode —
// the skill already defines lite/full/ultra, so the plugin only states which is active.
const RULES = fs.readFileSync(path.join(root, 'skills', 'plumber', 'SKILL.md'), 'utf8').match(FRONTMATTER)[2].trim();

const statePath = path.join(
  process.env.XDG_CONFIG_HOME || path.join(os.homedir(), '.config'),
  'opencode',
  '.plumber-active',
);

function readMode() {
  try {
    const mode = fs.readFileSync(statePath, 'utf8').trim();
    return MODES.includes(mode) ? mode : 'full';
  } catch {
    return 'full';
  }
}

function writeMode(mode) {
  fs.mkdirSync(path.dirname(statePath), { recursive: true });
  fs.writeFileSync(statePath, mode);
}

export default async () => {
  return {
    config: async (config) => {
      config.command ??= {};
      const commandDir = path.join(root, 'commands');
      for (const file of fs.readdirSync(commandDir).filter((f) => f.endsWith('.md'))) {
        const [, front, body] = fs.readFileSync(path.join(commandDir, file), 'utf8').match(FRONTMATTER);
        config.command[path.basename(file, '.md')] = {
          description: front.match(/description:\s*(.+)/)[1].trim(),
          template: body.trim(),
        };
      }
      // Mode switching needs this plugin's state file, so the command lives here.
      config.command.plumber = {
        description: 'Switch plumber intensity level (lite/full/ultra/off)',
        template: 'Switch to plumber $ARGUMENTS mode (default full). Confirm the active level in one line.',
      };
    },

    'experimental.chat.system.transform': async (_input, output) => {
      const mode = readMode();
      if (mode === 'off') return;
      output.system.push(`${RULES}\n\nActive intensity: ${mode}.`);
    },

    'command.execute.before': async (input) => {
      if (input?.command !== 'plumber') return;
      const mode = (input.arguments || '').trim();
      writeMode(MODES.includes(mode) ? mode : 'full');
    },
  };
};
