import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {
  PACKAGE_ROOT,
  readPackage,
  readRegistry,
  readSkillVersion,
  validateBundled,
} from '../src/registry.js';

test('package.json, registry.json and each SKILL.md agree', () => {
  assert.deepEqual(validateBundled(PACKAGE_ROOT), []);
  const pkg = readPackage();
  const registry = readRegistry();
  assert.equal(pkg.name, 'yq-skills');
  assert.equal(pkg.bin['yq-skills'], 'bin/yq-skills.js');
  assert.equal(registry.package, pkg.name);
  for (const [name, info] of Object.entries(registry.skills)) {
    assert.equal(readSkillVersion(path.join(PACKAGE_ROOT, info.path)), info.version, name);
    assert.match(info.version, /^\d+\.\d+\.\d+$/);
  }
});

test('both skills ship in the npm package but private/ and tests do not', () => {
  const pkg = readPackage();
  assert.ok(pkg.files.includes('skills'));
  assert.ok(pkg.files.includes('bin'));
  assert.ok(pkg.files.includes('src'));
  assert.ok(!pkg.files.includes('private'));
  assert.ok(!pkg.files.includes('test'));
  assert.ok(fs.existsSync(path.join(PACKAGE_ROOT, 'skills/yq-prd-pro/SKILL.md')));
  assert.ok(fs.existsSync(path.join(PACKAGE_ROOT, 'skills/yq-ppt-pro/SKILL.md')));
  const ignore = fs.readFileSync(path.join(PACKAGE_ROOT, '.gitignore'), 'utf8');
  assert.match(ignore, /^private\/$/m);
});

test('both SKILL.md files tell agents how to check and apply updates', () => {
  for (const name of ['yq-prd-pro', 'yq-ppt-pro']) {
    const text = fs.readFileSync(path.join(PACKAGE_ROOT, 'skills', name, 'SKILL.md'), 'utf8');
    assert.match(text, /npx -y yq-skills@latest check --json/, name);
    assert.match(text, /npx -y yq-skills@latest update/, name);
    assert.match(text, /metadata:\s*\n(?:.*\n)*?\s+version:/, name);
  }
});
