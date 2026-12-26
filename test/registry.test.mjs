import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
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

test('the npm package excludes generated Python bytecode', () => {
  const output = execFileSync('npm', ['pack', '--dry-run', '--json', '--ignore-scripts'], {
    cwd: PACKAGE_ROOT,
    encoding: 'utf8',
  });
  const [pack] = JSON.parse(output);
  const paths = pack.files.map((file) => file.path);
  assert.ok(paths.includes('skills/yq-ppt-pro/scripts/pptx_audit.py'));
  assert.ok(paths.every((file) => !file.includes('__pycache__') && !file.endsWith('.pyc')));
});

test('both SKILL.md files tell agents how to check and apply updates', () => {
  for (const name of ['yq-prd-pro', 'yq-ppt-pro']) {
    const text = fs.readFileSync(path.join(PACKAGE_ROOT, 'skills', name, 'SKILL.md'), 'utf8');
    assert.match(text, /npx -y yq-skills@latest check --json/, name);
    assert.match(text, /npx -y yq-skills@latest update/, name);
    assert.match(text, /metadata:\s*\n(?:.*\n)*?\s+version:/, name);
  }
});

test('both SKILL.md run the npm preflight before any other work', () => {
  for (const name of ['yq-prd-pro', 'yq-ppt-pro']) {
    const text = fs.readFileSync(path.join(PACKAGE_ROOT, 'skills', name, 'SKILL.md'), 'utf8');
    const sections = [...text.matchAll(/^## .+$/gm)];
    assert.equal(sections[0][0], '## 调用前自检：先确认自己是最新版（最高优先级）', name);
    const start = sections[0].index;
    const end = sections[1].index;
    const preflight = text.slice(start, end);
    assert.match(preflight, /npx -y yq-skills@latest check --json/, name);
    assert.match(preflight, new RegExp(`npx -y yq-skills@latest update ${name}`), name);
    assert.match(preflight, /updateAvailable/, name);
    assert.match(preflight, /locations/, name);
    assert.match(preflight, /不要传 `--target`/, name);
    assert.match(preflight, /不要传 `--force`/, name);
    assert.match(preflight, /重新加载本技能|读取.*最新版 `SKILL.md`/, name);
    assert.match(preflight, /同一次用户请求只做这一轮自检/, name);
  }
});
