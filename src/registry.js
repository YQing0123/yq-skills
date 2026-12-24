import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const PACKAGE_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const PACKAGE_NAME = 'yq-skills';

export function readJsonFile(filePath) {
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

export function readPackage(root = PACKAGE_ROOT) {
  return readJsonFile(path.join(root, 'package.json'));
}

export function readRegistry(root = PACKAGE_ROOT) {
  return readJsonFile(path.join(root, 'registry.json'));
}

/** Read the top-level YAML frontmatter block of SKILL.md. */
export function readFrontmatter(markdown) {
  const match = String(markdown).match(/^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/);
  return match ? match[1] : null;
}

/** Read metadata.version from a SKILL.md string without a YAML dependency. */
export function parseSkillVersion(markdown) {
  const front = readFrontmatter(markdown);
  if (!front) return null;
  const lines = front.split(/\r?\n/);
  let inMeta = false;
  for (const line of lines) {
    if (/^metadata:\s*$/.test(line)) {
      inMeta = true;
      continue;
    }
    if (inMeta) {
      if (/^\S/.test(line)) break;
      const match = line.match(/^\s+version:\s*["']?([0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)?)["']?\s*$/);
      if (match) return match[1];
    }
  }
  return null;
}

export function readSkillVersion(skillDir) {
  return parseSkillVersion(fs.readFileSync(path.join(skillDir, 'SKILL.md'), 'utf8'));
}

/** Bundled skills in registry order. */
export function bundledSkills(root = PACKAGE_ROOT) {
  const registry = readRegistry(root);
  return Object.entries(registry.skills).map(([name, info]) => ({
    name,
    version: info.version,
    description: info.description || '',
    path: path.join(root, info.path || path.join('skills', name)),
  }));
}

export function skillNames(root = PACKAGE_ROOT) {
  return Object.keys(readRegistry(root).skills);
}

/** Validate that registry.json, package.json and every SKILL.md agree. */
export function validateBundled(root = PACKAGE_ROOT) {
  const pkg = readPackage(root);
  const registry = readRegistry(root);
  const errors = [];
  if (registry.package !== PACKAGE_NAME || pkg.name !== PACKAGE_NAME) {
    errors.push(`registry.package/package.json name must both be ${PACKAGE_NAME}`);
  }
  if (registry.version !== pkg.version) errors.push('registry.version != package.json version');
  for (const [name, info] of Object.entries(registry.skills)) {
    const dir = path.join(root, info.path || path.join('skills', name));
    if (!fs.existsSync(path.join(dir, 'SKILL.md'))) {
      errors.push(`${name}: missing ${path.relative(root, dir)}/SKILL.md`);
      continue;
    }
    const actual = readSkillVersion(dir);
    if (!actual) errors.push(`${name}: metadata.version missing in SKILL.md`);
    else if (actual !== info.version) errors.push(`${name}: registry ${info.version} != SKILL.md ${actual}`);
    if ((pkg.yqSkills || {})[name] !== info.version) {
      errors.push(`${name}: package.json yqSkills ${(pkg.yqSkills || {})[name]} != registry ${info.version}`);
    }
  }
  for (const name of Object.keys(pkg.yqSkills || {})) {
    if (!(name in registry.skills)) errors.push(`${name}: in package.json yqSkills but not registry.json`);
  }
  return errors;
}
