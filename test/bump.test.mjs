import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { PACKAGE_ROOT } from '../src/registry.js';
import { bumpPatch, bumpVersion } from '../src/versions.js';

function readJson(root, file) {
  return JSON.parse(fs.readFileSync(path.join(root, file), 'utf8'));
}

test('bump honors package bump kind and skill bumps still advance the package patch', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'yq-skills-bump-test-'));
  try {
    fs.cpSync(PACKAGE_ROOT, root, {
      recursive: true,
      filter: (source) => {
        const rel = path.relative(PACKAGE_ROOT, source);
        return rel !== '.git' && !rel.startsWith(`.git${path.sep}`);
      },
    });

    const beforePkg = readJson(root, 'package.json');
    const beforeRegistry = readJson(root, 'registry.json');
    const beforePpt = beforeRegistry.skills['yq-ppt-pro'].version;

    let result = spawnSync(process.execPath, ['scripts/bump.mjs', 'package', 'minor'], {
      cwd: root,
      encoding: 'utf8',
    });
    assert.equal(result.status, 0, result.stderr);
    let pkg = readJson(root, 'package.json');
    let registry = readJson(root, 'registry.json');
    assert.equal(pkg.version, bumpVersion(beforePkg.version, 'minor'));
    assert.equal(registry.version, pkg.version);
    assert.equal(registry.skills['yq-ppt-pro'].version, beforePpt);
    assert.equal(pkg.yqSkills['yq-ppt-pro'], beforePpt);
    assert.match(
      fs.readFileSync(path.join(root, 'README.md'), 'utf8'),
      new RegExp(`当前包版本：\\*\\*${pkg.version.replaceAll('.', '\\.')}\\*\\*`),
    );
    assert.match(fs.readFileSync(path.join(root, 'CHANGELOG.md'), 'utf8'), new RegExp(`## \\[${pkg.version}\\]`));

    result = spawnSync(process.execPath, ['scripts/bump.mjs', 'yq-ppt-pro', 'patch'], {
      cwd: root,
      encoding: 'utf8',
    });
    assert.equal(result.status, 0, result.stderr);
    const nextPkg = readJson(root, 'package.json');
    registry = readJson(root, 'registry.json');
    assert.equal(registry.skills['yq-ppt-pro'].version, bumpPatch(beforePpt));
    assert.equal(nextPkg.yqSkills['yq-ppt-pro'], bumpPatch(beforePpt));
    assert.equal(nextPkg.version, bumpPatch(pkg.version));
    assert.match(
      fs.readFileSync(path.join(root, 'skills', 'yq-ppt-pro', 'SKILL.md'), 'utf8'),
      new RegExp(`version: "${bumpPatch(beforePpt)}"`),
    );
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
