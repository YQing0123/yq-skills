#!/usr/bin/env node
// Bump one or more skill versions and the npm package version; update every version table in sync.
// Usage: npm run bump -- <skill-name|all|package> <major|minor|patch|x.y.z> [--note "更新说明"]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { bumpPatch, bumpVersion, parseVersion } from '../src/versions.js';
import { parseSkillVersion, validateBundled } from '../src/registry.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const rawArgs = process.argv.slice(2);
let note = '';
const args = [];
for (let i = 0; i < rawArgs.length; i += 1) {
  if (rawArgs[i] === '--note') {
    note = rawArgs[i + 1] || '';
    i += 1;
  } else if (rawArgs[i].startsWith('--note=')) {
    note = rawArgs[i].slice('--note='.length);
  } else {
    args.push(rawArgs[i]);
  }
}
if (args.length < 2) {
  console.error('用法：npm run bump -- <skill-name|all|package> <major|minor|patch|x.y.z> [--note "更新说明"]');
  process.exit(2);
}
const [target, kind] = args;
const pkgPath = path.join(ROOT, 'package.json');
const registryPath = path.join(ROOT, 'registry.json');
const pkg = JSON.parse(fs.readFileSync(pkgPath, 'utf8'));
const registry = JSON.parse(fs.readFileSync(registryPath, 'utf8'));

if (target === 'package') {
  if (!['major', 'minor', 'patch'].includes(kind)) {
    console.error('package 只接受 major / minor / patch（仅升级 npm 包版本，不改技能版本）');
    process.exit(2);
  }
}
const names = target === 'package' ? [] : target === 'all' ? Object.keys(registry.skills) : [target];
for (const name of names) {
  if (!registry.skills[name]) {
    console.error(`未知技能：${name}。可选：${Object.keys(registry.skills).join(', ')} 或 all`);
    process.exit(2);
  }
}
if (target === 'all' && parseVersion(kind)) {
  console.error('all 只接受 major / minor / patch（两个技能各自在当前版本上递增）；要给两个技能设同一版本请分别执行。');
  process.exit(2);
}

function setSkillVersion(markdown, version) {
  const frontMatch = markdown.match(/^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/);
  if (!frontMatch) throw new Error('SKILL.md 缺少 frontmatter');
  const front = frontMatch[1];
  const before = markdown.slice(0, frontMatch.index);
  const after = markdown.slice(frontMatch.index + frontMatch[0].length);
  const lines = front.split(/\r?\n/);
  const metaIndex = lines.findIndex((line) => /^metadata:\s*$/.test(line));
  if (metaIndex === -1) {
    lines.push('metadata:', `  version: "${version}"`);
  } else {
    let end = metaIndex + 1;
    while (end < lines.length && /^\s+\S/.test(lines[end])) end += 1;
    let found = false;
    for (let i = metaIndex + 1; i < end; i += 1) {
      if (/^\s+version:\s*["']?[^"'#]+["']?\s*(?:#.*)?$/.test(lines[i])) {
        lines[i] = `  version: "${version}"`;
        found = true;
      }
    }
    if (!found) lines.splice(end, 0, `  version: "${version}"`);
  }
  const newFront = lines.join('\n');
  return `${before}---\n${newFront}\n---\n${after}`;
}

const date = (() => {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
})();
const changes = [];

for (const name of names) {
  const info = registry.skills[name];
  const skillDir = path.join(ROOT, info.path || path.join('skills', name));
  const skillPath = path.join(skillDir, 'SKILL.md');
  const oldText = fs.readFileSync(skillPath, 'utf8');
  const oldVersion = parseSkillVersion(oldText);
  if (!oldVersion) {
    console.error(`${name}: SKILL.md 缺少 metadata.version，先手动补上再运行`);
    process.exit(1);
  }
  if (oldVersion !== info.version) {
    console.error(`${name}: registry ${info.version} 与 SKILL.md ${oldVersion} 不一致，先修正再 bump`);
    process.exit(1);
  }
  const newVersion = bumpVersion(oldVersion, kind);
  fs.writeFileSync(skillPath, setSkillVersion(oldText, newVersion));
  info.version = newVersion;
  pkg.yqSkills[name] = newVersion;
  changes.push(`${name} ${oldVersion} → ${newVersion}`);

  const readmePath = path.join(skillDir, 'README.md');
  if (fs.existsSync(readmePath)) {
    let readme = fs.readFileSync(readmePath, 'utf8');
    readme = readme.replace(/^# (.+?) — v\d+\.\d+\.\d+$/m, `# $1 — v${newVersion}`);
    readme = readme.replace(/^版本：\d+\.\d+\.\d+(\s*｜\s*作者：.*)$/m, `版本：${newVersion}$1`);
    fs.writeFileSync(readmePath, readme);
  }
}

const oldPackageVersion = pkg.version;
pkg.version = target === 'package' ? bumpVersion(oldPackageVersion, kind) : bumpPatch(oldPackageVersion);
registry.version = pkg.version;
fs.writeFileSync(pkgPath, JSON.stringify(pkg, null, 2) + '\n');
fs.writeFileSync(registryPath, JSON.stringify(registry, null, 2) + '\n');

const rootReadmePath = path.join(ROOT, 'README.md');
if (fs.existsSync(rootReadmePath)) {
  let readme = fs.readFileSync(rootReadmePath, 'utf8');
  readme = readme.replace(/当前包版本：\*\*\d+\.\d+\.\d+\*\*/, `当前包版本：**${pkg.version}**`);
  fs.writeFileSync(rootReadmePath, readme);
}

const changelogPath = path.join(ROOT, 'CHANGELOG.md');
let changelog = fs.existsSync(changelogPath) ? fs.readFileSync(changelogPath, 'utf8') : '# 更新日志\n\n';
const changeLines = changes.length
  ? changes.map((line) => `- ${line}`)
  : ['- 仅包自身变更（文档、工具或打包内容），两个 skill 的版本不变'];
const entry = `## [${pkg.version}] - ${date}\n\n${changeLines.join('\n')}${note ? `：${note}` : ''}\n\n`;
if (changelog.startsWith('# 更新日志')) {
  const head = '# 更新日志\n\n';
  changelog = head + entry + changelog.slice(head.length);
} else {
  changelog = `# 更新日志\n\n${entry}${changelog}`;
}
fs.writeFileSync(changelogPath, changelog);

const errors = validateBundled(ROOT);
if (errors.length) {
  console.error('版本一致性检查失败：\n' + errors.join('\n'));
  process.exit(1);
}
console.log(`已更新：${changes.length ? changes.join('；') : '仅包版本（技能版本不变）'}`);
console.log(`npm 包版本：${oldPackageVersion} → ${pkg.version}`);
const commitLabel = changes.length
  ? changes.join('; ')
  : `yq-skills ${oldPackageVersion} → ${pkg.version}`;
console.log('\n下一步：');
console.log('  npm test');
console.log(`  git add -A && git commit -m "release: ${commitLabel}"`);
console.log(`  git tag v${pkg.version}`);
console.log('  git push && git push --tags');
console.log('  npm publish --access public --registry=https://registry.npmjs.org   # 当前手动发布方式');
console.log('  # 若已启用 GitHub Actions 自动发布，则推 tag 后等 Actions 完成，不要重复 npm publish');
