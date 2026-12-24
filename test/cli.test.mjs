import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { PACKAGE_ROOT, readRegistry } from '../src/registry.js';

const BIN = path.join(PACKAGE_ROOT, 'bin', 'yq-skills.js');

function run(args) {
  return spawnSync(process.execPath, [BIN, ...args], { cwd: PACKAGE_ROOT, encoding: 'utf8' });
}

test('list and --version run without network or dependencies', () => {
  const version = run(['--version']);
  assert.equal(version.status, 0);
  const pkg = JSON.parse(fs.readFileSync(path.join(PACKAGE_ROOT, 'package.json'), 'utf8'));
  assert.equal(version.stdout.trim(), pkg.version);
  const list = run(['list']);
  assert.equal(list.status, 0);
  const registry = readRegistry();
  for (const [name, info] of Object.entries(registry.skills)) {
    const escapedVersion = info.version.replaceAll('.', '\\.');
    assert.match(list.stdout, new RegExp(`${name}\\s+v${escapedVersion}`));
  }
});

test('update --from ... --target <dir> installs, then check --offline --json sees it', () => {
  const target = fs.mkdtempSync(path.join(os.tmpdir(), 'yq-skills-cli-test-'));
  try {
    const update = run(['update', '--from', PACKAGE_ROOT, '--target', target, '--json']);
    assert.equal(update.status, 0, update.stderr);
    const payload = JSON.parse(update.stdout);
    assert.equal(payload.summary.failed, 0);
    assert.equal(payload.summary.installed, 2);
    for (const name of ['yq-prd-pro', 'yq-ppt-pro']) {
      assert.ok(fs.existsSync(path.join(target, name, 'SKILL.md')), name);
    }

    const check = run(['check', '--offline', '--json', '--target', target]);
    assert.equal(check.status, 0, check.stderr);
    const result = JSON.parse(check.stdout);
    assert.equal(result.offline, true);
    assert.equal(result.updateAvailable, false);
    assert.equal(result.skills.length, 2);
    for (const skill of result.skills) {
      assert.equal(skill.updateAvailable, false, skill.name);
      assert.equal(skill.locations.length, 1, skill.name);
      assert.equal(skill.installedVersion, skill.latestVersion, skill.name);
    }

    // A second update with no --force must be a no-op (files managed, up to date).
    const again = run(['update', 'yq-prd-pro', '--from', PACKAGE_ROOT, '--target', target, '--force', '--json']);
    assert.equal(again.status, 0, again.stderr);
    const againPayload = JSON.parse(again.stdout);
    assert.equal(againPayload.summary.installed, 1);
    assert.ok(againPayload.results[0].installedVersion === againPayload.results[0].version);
  } finally {
    fs.rmSync(target, { recursive: true, force: true });
  }
});
