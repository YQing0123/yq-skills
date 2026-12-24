import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { compareVersions } from './versions.js';
import { readSkillVersion } from './registry.js';
import { readInstalledVersion } from './installed.js';

export const STATE_FILE = '.yq-skills-state.json';
export const BACKUP_DIR = '.yq-skills-backups';
const HASH_SKIP = new Set([STATE_FILE, '.DS_Store']);
const HASH_SKIP_DIRS = new Set(['.git', '__pycache__', 'node_modules']);

function listFiles(dir, base = dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    const rel = path.relative(base, full).split(path.sep).join('/');
    if (entry.isDirectory()) {
      if (HASH_SKIP_DIRS.has(entry.name)) continue;
      listFiles(full, base, out);
    } else if (entry.isFile()) {
      if (HASH_SKIP.has(rel) || /\.pyc$/.test(entry.name)) continue;
      out.push({ full, rel });
    }
  }
  return out;
}

/** Content hash of every managed file in a skill directory. */
export function hashTree(dir) {
  const hashes = {};
  for (const file of listFiles(dir)) {
    hashes[file.rel] = crypto.createHash('sha256').update(fs.readFileSync(file.full)).digest('hex');
  }
  return hashes;
}

export function statePath(skillDir) {
  return path.join(skillDir, STATE_FILE);
}

export function readState(skillDir) {
  try {
    const data = JSON.parse(fs.readFileSync(statePath(skillDir), 'utf8'));
    if (!data || data.schema !== 1 || typeof data.files !== 'object') return null;
    return data;
  } catch {
    return null;
  }
}

/** Detect whether an installed skill was hand-edited since it was installed. */
export function inspectInstalled(skillDir, skillName) {
  if (!fs.existsSync(skillDir)) return { exists: false, managed: false, modified: false, changed: [] };
  const state = readState(skillDir);
  if (!state || state.name !== skillName) {
    return { exists: true, managed: false, modified: false, changed: [] };
  }
  const current = hashTree(skillDir);
  const changed = [];
  for (const key of new Set([...Object.keys(state.files), ...Object.keys(current)])) {
    if (state.files[key] !== current[key]) changed.push(key);
  }
  return {
    exists: true,
    managed: true,
    modified: changed.length > 0,
    changed,
    stateVersion: state.version,
  };
}

export function writeState(skillDir, { name, version, packageVersion }) {
  const state = {
    schema: 1,
    name,
    version,
    package: 'yq-skills',
    packageVersion,
    installedAt: new Date().toISOString(),
    files: hashTree(skillDir),
  };
  fs.writeFileSync(statePath(skillDir), JSON.stringify(state, null, 2) + '\n');
  return state;
}

function uniquePath(candidate) {
  if (!fs.existsSync(candidate)) return candidate;
  for (let i = 2; i < 1000; i += 1) {
    const next = `${candidate}-${i}`;
    if (!fs.existsSync(next)) return next;
  }
  throw new Error(`Unable to allocate backup path: ${candidate}`);
}

/**
 * Install one skill from a package directory into targetRoot/<skill>.
 * Returns { status: 'installed' | 'skipped', reason?, backupPath? }.
 * Existing hand-edited or unmanaged installs are never overwritten unless force=true.
 */
export function installFromDirectory({
  sourcePackageRoot,
  skillName,
  version,
  targetRoot,
  packageVersion,
  force = false,
}) {
  const sourceDir = path.join(sourcePackageRoot, 'skills', skillName);
  if (!fs.existsSync(path.join(sourceDir, 'SKILL.md'))) {
    throw new Error(`Source skill not found: ${skillName} (${sourceDir})`);
  }
  const sourceVersion = readSkillVersion(sourceDir);
  const expectedVersion = version || sourceVersion;
  if (!sourceVersion) throw new Error(`${skillName}: source SKILL.md has no metadata.version`);
  if (expectedVersion !== sourceVersion) {
    throw new Error(`${skillName}: source version ${sourceVersion} does not match expected ${expectedVersion}`);
  }

  const dest = path.join(targetRoot, skillName);
  const local = inspectInstalled(dest, skillName);
  const installedVersion = local.exists ? readInstalledVersion(dest) : null;

  if (local.exists && !force) {
    if (!local.managed) return { status: 'skipped', skill: skillName, reason: 'unmanaged', installedVersion, targetPath: dest, version: sourceVersion };
    if (local.modified) return { status: 'skipped', skill: skillName, reason: 'locally-modified', installedVersion, targetPath: dest, version: sourceVersion, changed: local.changed };
    if (installedVersion && compareVersions(installedVersion, sourceVersion) >= 0) {
      return { status: 'skipped', skill: skillName, reason: 'up-to-date', installedVersion, targetPath: dest, version: sourceVersion };
    }
  }

  fs.mkdirSync(targetRoot, { recursive: true });
  const tempDir = fs.mkdtempSync(path.join(targetRoot, `.yq-skills-tmp-${skillName}-`));
  let backupPath = null;
  try {
    fs.cpSync(sourceDir, tempDir, { recursive: true, force: true });
    writeState(tempDir, { name: skillName, version: sourceVersion, packageVersion: packageVersion || 'unknown' });

    if (fs.existsSync(dest)) {
      const backupRoot = path.join(targetRoot, BACKUP_DIR);
      fs.mkdirSync(backupRoot, { recursive: true });
      const stamp = new Date().toISOString().replace(/[:.]/g, '-');
      backupPath = uniquePath(path.join(backupRoot, `${skillName}-${installedVersion || 'unknown'}-${stamp}`));
      fs.renameSync(dest, backupPath);
    }
    try {
      fs.renameSync(tempDir, dest);
    } catch (error) {
      if (backupPath && fs.existsSync(backupPath)) fs.renameSync(backupPath, dest);
      throw error;
    }
  } catch (error) {
    if (fs.existsSync(tempDir)) fs.rmSync(tempDir, { recursive: true, force: true });
    throw error;
  }
  return {
    status: 'installed',
    skill: skillName,
    version: sourceVersion,
    installedVersion,
    targetPath: dest,
    backupPath,
    replaced: Boolean(local.exists),
  };
}

/** Verify npm dist.integrity (SRI) and/or dist.shasum when present. */
export function verifyTarball(buffer, dist = {}) {
  if (dist.integrity) {
    const candidates = String(dist.integrity).split(/\s+/).filter(Boolean);
    for (const sri of candidates) {
      const match = sri.match(/^(sha512|sha256|sha384|sha1)-(.+)$/);
      if (!match) continue;
      const actual = crypto.createHash(match[1]).update(buffer).digest('base64');
      if (actual === match[2]) return true;
    }
    throw new Error('Tarball integrity check failed (dist.integrity mismatch)');
  }
  if (dist.shasum) {
    const actual = crypto.createHash('sha1').update(buffer).digest('hex');
    if (actual !== dist.shasum) throw new Error('Tarball shasum check failed');
    return true;
  }
  return false; // no checksum supplied
}

/** Download and extract an npm tarball into a temp directory. Caller must clean it up. */
export async function extractTarball(tarball, dist = {}, options = {}) {
  const response = await fetch(tarball, {
    headers: { 'user-agent': 'yq-skills-cli' },
    signal: AbortSignal.timeout(options.timeoutMs || 60000),
  });
  if (!response.ok) throw new Error(`Tarball download failed: HTTP ${response.status}`);
  const buffer = Buffer.from(await response.arrayBuffer());
  verifyTarball(buffer, dist);
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'yq-skills-'));
  const archive = path.join(work, 'package.tgz');
  fs.writeFileSync(archive, buffer);
  const extractDir = path.join(work, 'extract');
  fs.mkdirSync(extractDir);
  const tar = spawnSync('tar', ['-xzf', archive, '-C', extractDir], { encoding: 'utf8' });
  if (tar.error) {
    fs.rmSync(work, { recursive: true, force: true });
    throw new Error(`Cannot extract tarball (tar is required): ${tar.error.message}`);
  }
  if (tar.status !== 0) {
    fs.rmSync(work, { recursive: true, force: true });
    throw new Error(`tar failed: ${tar.stderr || tar.stdout || `exit ${tar.status}`}`);
  }
  const root = path.join(extractDir, 'package');
  if (!fs.existsSync(path.join(root, 'registry.json'))) {
    fs.rmSync(work, { recursive: true, force: true });
    throw new Error('Downloaded package has an unexpected layout (missing package/registry.json)');
  }
  return { root, cleanup: () => fs.rmSync(work, { recursive: true, force: true }) };
}
