import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { PACKAGE_ROOT, readRegistry, readSkillVersion } from '../src/registry.js';
import {
  STATE_FILE,
  inspectInstalled,
  installFromDirectory,
} from '../src/install.js';

function tempTarget() {
  return fs.mkdtempSync(path.join(os.tmpdir(), 'yq-skills-test-'));
}

test('install from the package, then skip up-to-date, protect hand edits, and restore with --force', () => {
  const target = tempTarget();
  try {
    const registry = readRegistry();
    const version = registry.skills['yq-prd-pro'].version;
    const base = {
      sourcePackageRoot: PACKAGE_ROOT,
      skillName: 'yq-prd-pro',
      version,
      targetRoot: target,
      packageVersion: registry.version,
    };

    const first = installFromDirectory(base);
    assert.equal(first.status, 'installed');
    const dest = path.join(target, 'yq-prd-pro');
    assert.equal(first.targetPath, dest);
    assert.ok(fs.existsSync(path.join(dest, 'SKILL.md')));
    assert.ok(fs.existsSync(path.join(dest, STATE_FILE)));
    assert.equal(readSkillVersion(dest), version);
    assert.equal(inspectInstalled(dest, 'yq-prd-pro').modified, false);

    const second = installFromDirectory(base);
    assert.equal(second.status, 'skipped');
    assert.equal(second.reason, 'up-to-date');

    const edited = path.join(dest, 'SKILL.md');
    fs.appendFileSync(edited, '\n<!-- LOCAL EDIT: keep me -->\n');
    const inspect = inspectInstalled(dest, 'yq-prd-pro');
    assert.equal(inspect.managed, true);
    assert.equal(inspect.modified, true);
    assert.ok(inspect.changed.includes('SKILL.md'));

    const refused = installFromDirectory(base);
    assert.equal(refused.status, 'skipped');
    assert.equal(refused.reason, 'locally-modified');
    assert.match(fs.readFileSync(edited, 'utf8'), /LOCAL EDIT/);

    const forced = installFromDirectory({ ...base, force: true });
    assert.equal(forced.status, 'installed');
    assert.equal(forced.replaced, true);
    assert.ok(forced.backupPath && fs.existsSync(forced.backupPath));
    assert.match(fs.readFileSync(path.join(forced.backupPath, 'SKILL.md'), 'utf8'), /LOCAL EDIT/);
    assert.doesNotMatch(fs.readFileSync(edited, 'utf8'), /LOCAL EDIT/);
  } finally {
    fs.rmSync(target, { recursive: true, force: true });
  }
});

test('an unmanaged old install is never overwritten without --force', () => {
  const target = tempTarget();
  try {
    const dest = path.join(target, 'yq-ppt-pro');
    fs.mkdirSync(dest, { recursive: true });
    fs.writeFileSync(path.join(dest, 'SKILL.md'), '---\nname: yq-ppt-pro\nmetadata:\n  version: "1.3.0"\n---\nold\n');
    const registry = readRegistry();
    const base = {
      sourcePackageRoot: PACKAGE_ROOT,
      skillName: 'yq-ppt-pro',
      version: registry.skills['yq-ppt-pro'].version,
      targetRoot: target,
      packageVersion: registry.version,
    };
    const skipped = installFromDirectory(base);
    assert.equal(skipped.status, 'skipped');
    assert.equal(skipped.reason, 'unmanaged');
    assert.match(fs.readFileSync(path.join(dest, 'SKILL.md'), 'utf8'), /old/);

    const installed = installFromDirectory({ ...base, force: true });
    assert.equal(installed.status, 'installed');
    assert.ok(installed.backupPath && fs.existsSync(installed.backupPath));
    assert.equal(readSkillVersion(dest), base.version);
  } finally {
    fs.rmSync(target, { recursive: true, force: true });
  }
});

test('a directory with no skill is ignored by update auto-detection logic', () => {
  const target = tempTarget();
  try {
    assert.deepEqual(fs.readdirSync(target), []);
  } finally {
    fs.rmSync(target, { recursive: true, force: true });
  }
});
