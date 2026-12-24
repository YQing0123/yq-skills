import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { readSkillVersion } from './registry.js';

/** Known skill-directory families. All of them are a parent directory containing <skill-name>/SKILL.md. */
export function knownTargets() {
  const home = os.homedir();
  return {
    dsh: { label: 'dsh', root: path.join(home, '.dsh', 'skills') },
    codex: { label: 'codex', root: path.join(home, '.codex', 'skills') },
    claude: { label: 'claude', root: path.join(home, '.claude', 'skills') },
  };
}

function canonicalRoot(root) {
  try {
    return fs.realpathSync(root);
  } catch {
    return path.resolve(root);
  }
}

/** Resolve --target values: a known name or an arbitrary skills parent directory. */
export function resolveTarget(token, known = knownTargets()) {
  if (Object.prototype.hasOwnProperty.call(known, token)) {
    const target = known[token];
    return { ...target, root: canonicalRoot(target.root), custom: false };
  }
  let value = token;
  if (value === '~') value = os.homedir();
  else if (value.startsWith('~/')) value = path.join(os.homedir(), value.slice(2));
  return { label: token, root: canonicalRoot(path.resolve(value)), custom: true };
}

function dedupe(targets) {
  const seen = new Set();
  return targets.filter((target) => {
    if (seen.has(target.root)) return false;
    seen.add(target.root);
    return true;
  });
}

/** For check: every known target plus any explicit ones (deduped by real path). */
export function targetsForCheck(tokens = []) {
  const known = knownTargets();
  if (tokens && tokens.length > 0) return dedupe(tokens.map((token) => resolveTarget(token, known)));
  return dedupe(Object.values(known).map((target) => ({ ...target, root: canonicalRoot(target.root), custom: false })));
}

/** For update without --target: use known targets where at least one skill is already installed. */
export function autoDetectTargets(names) {
  const known = knownTargets();
  const found = Object.values(known)
    .map((target) => ({ ...target, root: canonicalRoot(target.root), custom: false }))
    .filter((target) => names.some((name) => fs.existsSync(path.join(target.root, name, 'SKILL.md'))));
  return dedupe(found);
}

export function targetsFromTokens(tokens) {
  if (!tokens || tokens.length === 0) return [];
  const known = knownTargets();
  return dedupe(tokens.map((token) => resolveTarget(token, known)));
}

export function readInstalledVersion(skillDir) {
  try {
    return readSkillVersion(skillDir);
  } catch {
    return null;
  }
}

/** Scan all targets and return one record per existing installed skill. */
export function scanInstalled(targets, names) {
  const records = [];
  for (const target of targets) {
    for (const name of names) {
      const dir = path.join(target.root, name);
      const skillFile = path.join(dir, 'SKILL.md');
      if (!fs.existsSync(skillFile)) continue;
      records.push({
        skill: name,
        version: readInstalledVersion(dir),
        path: dir,
        root: target.root,
        target: target.label,
      });
    }
  }
  return records;
}

export function formatPath(filePath) {
  const home = os.homedir();
  return filePath.startsWith(home + path.sep) ? `~${filePath.slice(home.length)}` : filePath;
}
