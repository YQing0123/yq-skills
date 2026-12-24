// Minimal semantic-version helpers (major.minor.patch, optional pre-release/build ignored for ordering).
// YQ skills use plain x.y.z versions; this avoids adding a dependency for a three-number comparison.

export function parseVersion(value) {
  const match = String(value ?? '').trim().match(/^v?(\d+)\.(\d+)\.(\d+)(?:[-+][0-9A-Za-z.-]+)?$/);
  if (!match) return null;
  return [Number(match[1]), Number(match[2]), Number(match[3])];
}

export function compareVersions(a, b) {
  const pa = parseVersion(a);
  const pb = parseVersion(b);
  if (!pa) throw new Error(`Invalid version: ${a}`);
  if (!pb) throw new Error(`Invalid version: ${b}`);
  for (let i = 0; i < 3; i += 1) {
    if (pa[i] !== pb[i]) return pa[i] > pb[i] ? 1 : -1;
  }
  return 0;
}

export function isNewer(candidate, current) {
  return compareVersions(candidate, current) > 0;
}

export function bumpPatch(version) {
  const parsed = parseVersion(version);
  if (!parsed) throw new Error(`Invalid version: ${version}`);
  return `${parsed[0]}.${parsed[1]}.${parsed[2] + 1}`;
}

export function bumpVersion(version, kind) {
  const parsed = parseVersion(version);
  if (!parsed) throw new Error(`Invalid version: ${version}`);
  if (kind === 'major') return `${parsed[0] + 1}.0.0`;
  if (kind === 'minor') return `${parsed[0]}.${parsed[1] + 1}.0`;
  if (kind === 'patch') return `${parsed[0]}.${parsed[1]}.${parsed[2] + 1}`;
  if (parseVersion(kind)) return parseVersion(kind).join('.');
  throw new Error(`Unknown bump kind: ${kind} (use major, minor, patch or an exact x.y.z)`);
}
