import { PACKAGE_NAME, PACKAGE_ROOT, readRegistry } from './registry.js';

export const DEFAULT_REGISTRIES = [
  'https://registry.npmjs.org',
  'https://registry.npmmirror.com',
];

/**
 * Accepted --registry forms:
 *   https://registry.npmjs.org
 *   https://registry.npmjs.org/        (a registry base)
 *   https://registry.npmjs.org/yq-skills/latest   (a full metadata URL)
 */
export function metadataUrl(registry, packageName = PACKAGE_NAME) {
  const trimmed = registry.replace(/\/+$/, '');
  if (/\/latest$/.test(trimmed)) return trimmed;
  return `${trimmed}/${encodeURIComponent(packageName)}/latest`;
}

export function latestFromPackageMeta(meta, registryUrl) {
  if (!meta || typeof meta !== 'object') throw new Error('registry returned invalid metadata');
  if (meta.error) throw new Error(meta.error);
  const version = meta.version;
  const tarball = meta.dist && meta.dist.tarball;
  if (typeof version !== 'string' || typeof tarball !== 'string') {
    throw new Error('registry metadata is missing version or dist.tarball');
  }
  let skills = meta.yqSkills;
  if (!skills || typeof skills !== 'object' || Array.isArray(skills)) {
    throw new Error('registry metadata is missing the yqSkills version table');
  }
  // Allow either { "yq-ppt-pro": "1.3.1" } (current) or
  // { "yq-ppt-pro": { "version": "1.3.1" } } (forward-compatible).
  skills = Object.fromEntries(
    Object.entries(skills).map(([name, value]) => [
      name,
      typeof value === 'string' ? value : value && value.version,
    ]),
  );
  return { registryUrl, version, tarball, skills, dist: meta.dist, raw: meta };
}

/**
 * Fetch the latest npm package metadata. Tries each registry in order.
 * `options.registry` means "use only this registry".
 */
export async function fetchLatest(option = {}) {
  const registries = option.registry ? [option.registry] : option.registries || DEFAULT_REGISTRIES;
  const errors = [];
  for (const registry of registries) {
    const url = metadataUrl(registry);
    try {
      const response = await fetch(url, {
        headers: { accept: 'application/json', 'user-agent': 'yq-skills-cli' },
        signal: AbortSignal.timeout(option.timeoutMs || 10000),
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const meta = await response.json();
      return latestFromPackageMeta(meta, registry);
    } catch (error) {
      errors.push(`${url}: ${error.message || error}`);
    }
  }
  const hint = registries.length === 1 ? optionsHint(option.registry) : '';
  throw new Error(`无法读取 npm 最新版本：\n  ${errors.join('\n  ')}${hint}`);
}

function optionsHint(registry) {
  if (!registry) return '';
  return '\n  若填写的是自定义 registry，请确认以 https:// 开头，且能直接访问该包。';
}

/** Offline mode: use the registry.json bundled in this package. */
export function latestFromBundle(root = PACKAGE_ROOT) {
  const registry = readRegistry(root);
  const skills = Object.fromEntries(Object.entries(registry.skills).map(([name, info]) => [name, info.version]));
  return {
    registryUrl: 'bundled registry.json',
    version: registry.version,
    tarball: null,
    skills,
    offline: true,
  };
}
