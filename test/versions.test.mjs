import test from 'node:test';
import assert from 'node:assert/strict';
import { bumpPatch, bumpVersion, compareVersions, isNewer, parseVersion } from '../src/versions.js';

test('parseVersion accepts x.y.z and rejects malformed input', () => {
  assert.deepEqual(parseVersion('1.2.3'), [1, 2, 3]);
  assert.deepEqual(parseVersion('v2.0.1'), [2, 0, 1]);
  assert.deepEqual(parseVersion('1.2.3-beta.1'), [1, 2, 3]);
  assert.equal(parseVersion('1.2'), null);
  assert.equal(parseVersion('latest'), null);
});

test('compareVersions orders numerically, not lexically', () => {
  assert.equal(compareVersions('1.3.10', '1.3.2'), 1);
  assert.equal(compareVersions('1.0.0', '1.0.0'), 0);
  assert.equal(compareVersions('0.9.9', '1.0.0'), -1);
  assert.equal(isNewer('1.3.1', '1.3.0'), true);
  assert.equal(isNewer('1.3.0', '1.3.0'), false);
  assert.throws(() => compareVersions('nope', '1.0.0'));
});

test('bumpVersion covers semver kinds and exact versions', () => {
  assert.equal(bumpVersion('1.3.1', 'patch'), '1.3.2');
  assert.equal(bumpVersion('1.3.1', 'minor'), '1.4.0');
  assert.equal(bumpVersion('1.3.1', 'major'), '2.0.0');
  assert.equal(bumpVersion('1.3.1', '1.5.0'), '1.5.0');
  assert.equal(bumpPatch('1.0.9'), '1.0.10');
  assert.throws(() => bumpVersion('1.3.1', 'banana'));
});
