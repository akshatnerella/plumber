import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';

import plugin from '../.opencode/plugins/plumber.mjs';

const rules = fs.readFileSync(new URL('../src/rules.md', import.meta.url), 'utf8').trim();

test('adds the ruleset to every system prompt', async () => {
  const hooks = await plugin();
  const output = { system: [] };
  await hooks['experimental.chat.system.transform']({}, output);
  assert.deepEqual(output.system, [rules]);
});

test('registers exactly one command, /plumber, carrying the request', async () => {
  const hooks = await plugin();
  const config = {};
  await hooks.config(config);
  assert.deepEqual(Object.keys(config.command), ['plumber']);
  assert.match(config.command.plumber.template, /\$ARGUMENTS/);
  assert.match(config.command.plumber.template, /## Fix mode/);
});

test('keeps commands the user already configured', async () => {
  const hooks = await plugin();
  const config = { command: { mine: { template: 'x' } } };
  await hooks.config(config);
  assert.ok(config.command.mine);
});
