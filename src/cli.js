import path from 'node:path';
import fs from 'node:fs';
import { PACKAGE_ROOT, PACKAGE_NAME, readPackage, readRegistry, readSkillVersion, bundledSkills } from './registry.js';
import { compareVersions } from './versions.js';
import { fetchLatest, latestFromBundle } from './remote.js';
import {
  autoDetectTargets,
  formatPath,
  scanInstalled,
  targetsForCheck,
  targetsFromTokens,
} from './installed.js';
import { extractTarball, installFromDirectory } from './install.js';

const HELP = `yq-skills — YQ 系列 Agent Skills 的统一安装与更新工具

用法：
  yq-skills list                                   显示随包技能与版本
  yq-skills check [选项]                           检查已安装版本是否有更新
  yq-skills update [技能...] [选项]                更新（或补装）技能
  yq-skills --version                              显示 CLI 包版本
  yq-skills --help

check 选项：
  --json                    输出机器可读 JSON
  --offline                 不联网，用本包内置 registry.json 作对照
  --target <name|目录>      只检查该位置（dsh / codex / claude，或外层技能目录；可多次）
  --registry <url>          只使用指定的 npm registry 基址

update 选项：
  --target <name|目录>      要安装到的位置（dsh / codex / claude，或外层技能目录）
                            省略时只更新已装好的技能，不补装缺失项；首次安装必须指定
  --force                   覆盖前先备份旧目录；用于首次接管旧安装或确认覆盖本机手改
  --from <包目录>           用本地包目录作更新源（开发/离线测试用，不联网）
  --json                    输出机器可读 JSON
  --registry <url>          只使用指定的 npm registry 基址

示例：
  npx -y yq-skills@latest check
  npx -y yq-skills@latest update --target dsh
  npx -y yq-skills@latest update --target codex
  npx -y yq-skills@latest update yq-ppt-pro --target dsh --force

说明：
  · 默认检查 ~/.dsh/skills、~/.codex/skills、~/.claude/skills 三处的安装；指定 --target 则只看该处。
  · 首次安装请用 --target 指定位置；之后 update 会自动更新已发现的安装（也支持 codex / claude / dsh 或任意目录）。
  · 每个技能目录内的 .yq-skills-state.json 记录文件哈希；本地手改会被检测，默认不覆盖。
  · 覆盖前旧目录备份到技能目录同级的 .yq-skills-backups/。`;

class CliError extends Error {}

export function parseArgv(argv) {
  const flags = { targets: [], json: false, force: false, offline: false, from: null, registry: null, help: false, version: false };
  const positional = [];
  const valueFlags = new Map([
    ['--target', 'targets'],
    ['--from', 'from'],
    ['--registry', 'registry'],
  ]);
  const boolFlags = new Map([
    ['--json', 'json'],
    ['--force', 'force'],
    ['--offline', 'offline'],
    ['--help', 'help'],
    ['-h', 'help'],
    ['--version', 'version'],
    ['-v', 'version'],
  ]);
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (valueFlags.has(arg)) {
      const value = argv[i + 1];
      if (value === undefined || value.startsWith('--')) throw new CliError(`${arg} 需要一个值`);
      i += 1;
      applyValue(valueFlags.get(arg), value, flags);
      continue;
    }
    if (arg.startsWith('--') && arg.includes('=')) {
      const at = arg.indexOf('=');
      const key = arg.slice(0, at);
      const value = arg.slice(at + 1);
      if (!valueFlags.has(key)) throw new CliError(`未知选项：${key}`);
      if (!value) throw new CliError(`${key} 需要一个值`);
      applyValue(valueFlags.get(key), value, flags);
      continue;
    }
    if (boolFlags.has(arg)) {
      flags[boolFlags.get(arg)] = true;
      continue;
    }
    if (arg.startsWith('-')) throw new CliError(`未知选项：${arg}`);
    positional.push(arg);
  }
  return { flags, positional };
}

function applyValue(key, value, flags) {
  if (key === 'targets') flags.targets.push(value);
  else flags[key] = value;
}

function printList() {
  const pkg = readPackage();
  const registry = readRegistry();
  console.log(`yq-skills ${pkg.version} — 随包技能（registry.json）`);
  for (const [name, info] of Object.entries(registry.skills)) {
    console.log(`  ${name}  v${info.version}`);
    if (info.description) console.log(`    ${info.description}`);
  }
  console.log('\n检查更新：npx -y yq-skills@latest check');
}

function validateNames(names) {
  const allowed = new Set(bundledSkills().map((s) => s.name));
  const bad = names.filter((name) => !allowed.has(name));
  if (bad.length) throw new CliError(`未知技能：${bad.join(', ')}。可选：${[...allowed].join(', ')}`);
  return names.length ? names : [...allowed];
}

async function getRemote(flags, { offlineAllowed = true } = {}) {
  if (offlineAllowed && flags.offline) return latestFromBundle();
  return fetchLatest({ registry: flags.registry || undefined });
}

function outputCheck(remote, targets, records, names) {
  const skillResults = [];
  let anyUpdate = false;
  for (const name of names) {
    const latest = remote.skills[name];
    if (!latest) throw new CliError(`registry 元数据缺少技能 ${name} 的版本`);
    const locations = records
      .filter((record) => record.skill === name)
      .map((record) => ({
        path: record.path,
        displayPath: formatPath(record.path),
        target: record.target,
        version: record.version,
        updateAvailable: !record.version || (() => { try { return compareVersions(latest, record.version) > 0; } catch { return true; } })(),
      }));
    const highest = locations
      .filter((location) => location.version)
      .sort((a, b) => compareVersions(b.version, a.version))[0];
    const updateAvailable = locations.length === 0 || locations.some((location) => location.updateAvailable);
    if (updateAvailable) anyUpdate = true;
    skillResults.push({
      name,
      latestVersion: latest,
      installedVersion: highest ? highest.version : null,
      updateAvailable,
      locations,
    });
  }
  return {
    package: PACKAGE_NAME,
    latestPackageVersion: remote.version,
    latestSource: remote.registryUrl,
    offline: Boolean(remote.offline),
    skills: skillResults,
    updateAvailable: anyUpdate,
    updateCommand: 'npx -y yq-skills@latest update',
  };
}

function printCheck(result) {
  console.log(`yq-skills 最新包版本 ${result.latestPackageVersion}（来源：${result.latestSource}${result.offline ? '，离线对照' : ''}）`);
  for (const skill of result.skills) {
    if (skill.locations.length === 0) {
      console.log(`  ○ ${skill.name}  未安装  最新 v${skill.latestVersion}`);
      continue;
    }
    for (const location of skill.locations) {
      const mark = location.updateAvailable ? '↑' : '✓';
      const state = location.version ? `已装 v${location.version}` : '版本未知';
      console.log(`  ${mark} ${skill.name}  ${state} / 最新 v${skill.latestVersion}  ${location.displayPath}`);
    }
  }
  if (result.updateAvailable) {
    console.log('\n有可安装/更新的技能。运行：npx -y yq-skills@latest update');
    console.log('（首次安装请指定 --target dsh / codex / claude；旧的手工安装首次接管需加 --force，CLI 会先备份。）');
  } else {
    console.log('\n全部已安装的 YQ 技能均为最新版本。');
  }
}

async function commandCheck(flags) {
  const names = validateNames([]);
  const remote = await getRemote(flags);
  const targets = targetsForCheck(flags.targets);
  const records = scanInstalled(targets, names);
  const result = outputCheck(remote, targets, records, names);
  if (flags.json) console.log(JSON.stringify(result, null, 2));
  else printCheck(result);
  return 0;
}

function summarizeUpdateResults(results) {
  const summary = { installed: 0, skipped: 0, failed: 0 };
  for (const result of results) {
    if (result.status === 'installed') summary.installed += 1;
    else if (result.status === 'failed') summary.failed += 1;
    else summary.skipped += 1;
  }
  return summary;
}

function printUpdateResults(results) {
  for (const result of results) {
    const where = formatPath(result.targetPath || result.targetRoot || '');
    if (result.status === 'installed') {
      const from = result.installedVersion ? `（原 v${result.installedVersion}）` : '（新安装）';
      console.log(`  ✓ ${result.skill} → v${result.version}  ${where} ${from}`);
      if (result.backupPath) console.log(`    旧目录已备份：${formatPath(result.backupPath)}`);
    } else if (result.status === 'skipped' && result.reason === 'up-to-date') {
      console.log(`  = ${result.skill} 已是最新 v${result.version}  ${where}`);
    } else if (result.status === 'skipped' && result.reason === 'unmanaged') {
      console.log(`  ! 跳过 ${result.skill}（${where}）：该目录不受 yq-skills 管理（可能是旧的手工/插件安装）。`);
      console.log('    确认旧目录中的本地改动可被替换后，加 --force 重试；CLI 会先把旧目录备份到 .yq-skills-backups/。');
    } else if (result.status === 'skipped' && result.reason === 'locally-modified') {
      const files = result.changed && result.changed.length ? result.changed.slice(0, 8).join(', ') : '未知';
      console.log(`  ! 跳过 ${result.skill}（${where}）：检测到本地修改：${files}${result.changed.length > 8 ? ' …' : ''}`);
      console.log('    请先备份/提交这些修改；若确认用官方版覆盖，加 --force 重试。');
    } else if (result.status === 'failed') {
      console.log(`  ✗ ${result.skill}（${where}）更新失败：${result.error}`);
    } else {
      console.log(`  ? ${result.skill}: ${JSON.stringify(result)}`);
    }
  }
}

async function commandUpdate(namesArg, flags) {
  const names = validateNames(namesArg);
  let sourceRoot;
  let remote;
  let cleanup = null;
  try {
    if (flags.from) {
      sourceRoot = path.resolve(flags.from);
      let sourceRegistry;
      try {
        sourceRegistry = readRegistry(sourceRoot);
        readPackage(sourceRoot);
      } catch (error) {
        throw new CliError(`--from 目录不是有效的 yq-skills 包目录：${sourceRoot}（${error.message}）`);
      }
      remote = {
        registryUrl: `local:${sourceRoot}`,
        version: sourceRegistry.version,
        skills: Object.fromEntries(Object.entries(sourceRegistry.skills).map(([name, info]) => [name, info.version])),
        tarball: null,
        offline: true,
      };
    } else {
      remote = await getRemote({ ...flags, offline: false });
      if (!remote.tarball) throw new CliError('registry 元数据缺少 tarball 地址');
      const extracted = await extractTarball(remote.tarball, remote.dist || {});
      cleanup = extracted.cleanup;
      sourceRoot = extracted.root;
    }

    for (const name of names) {
      if (!remote.skills[name]) throw new CliError(`registry 元数据缺少技能 ${name} 的版本`);
      if (!sourceRoot) throw new CliError('未解析到更新源目录');
      if (!readSkillVersion(path.join(sourceRoot, 'skills', name)) && flags.from) {
        throw new CliError(`本地源包缺少技能 ${name}：${path.join(sourceRoot, 'skills', name)}`);
      }
    }

    let targets;
    let autoDetected = false;
    if (flags.targets.length) targets = targetsFromTokens(flags.targets);
    else {
      targets = autoDetectTargets(names);
      autoDetected = true;
      if (targets.length === 0) {
        throw new CliError('没有检测到已安装的 YQ 技能。首次安装请指定 --target dsh / codex / claude，或目标技能目录路径（--target <目录>）。');
      }
    }

    const results = [];
    for (const target of targets) {
      for (const name of names) {
        // Without --target, updating must never add a skill that was not installed there.
        if (autoDetected && !fs.existsSync(path.join(target.root, name, 'SKILL.md'))) continue;
        const version = remote.skills[name];
        try {
          const result = installFromDirectory({
            sourcePackageRoot: sourceRoot,
            skillName: name,
            version,
            targetRoot: target.root,
            packageVersion: remote.version,
            force: Boolean(flags.force),
          });
          results.push({ ...result, target: target.label, targetRoot: target.root });
        } catch (error) {
          results.push({ status: 'failed', skill: name, target: target.label, targetRoot: target.root, error: error.message || String(error), version });
        }
      }
    }
    const summary = summarizeUpdateResults(results);
    if (flags.json) {
      console.log(JSON.stringify({ package: PACKAGE_NAME, source: remote.registryUrl, packageVersion: remote.version, targets: targets.map((t) => ({ label: t.label, root: t.root })), results, summary }, null, 2));
    } else {
      console.log(`yq-skills：从 ${remote.registryUrl} 更新 ${names.join(', ')}`);
      printUpdateResults(results);
      console.log(`\n完成：安装/更新 ${summary.installed}，跳过 ${summary.skipped}，失败 ${summary.failed}。`);
      console.log('新开一个 Agent 会话（或重新载入技能）后使用新版本。');
    }
    return summary.failed ? 1 : 0;
  } finally {
    if (cleanup) cleanup();
  }
}

export async function main(argv) {
  let parsed;
  try {
    parsed = parseArgv(argv);
  } catch (error) {
    console.error(`yq-skills: ${error.message}`);
    return 2;
  }
  const { flags, positional } = parsed;
  const command = positional[0];
  if (flags.help) {
    console.log(HELP);
    return 0;
  }
  if (flags.version) {
    console.log(readPackage().version);
    return 0;
  }
  if (!command) {
    console.log(HELP);
    return 2;
  }
  try {
    if (command === 'list') {
      printList();
      return 0;
    }
    if (command === 'check') {
      if (positional.length > 1) throw new CliError('check 不接受技能名参数，请直接运行 yq-skills check');
      return await commandCheck(flags);
    }
    if (command === 'update') {
      return await commandUpdate(positional.slice(1), flags);
    }
    throw new CliError(`未知命令：${command}`);
  } catch (error) {
    if (error instanceof CliError || error.name === 'Error') {
      console.error(`yq-skills: ${error.message || error}`);
      return 1;
    }
    console.error(error);
    return 1;
  }
}
