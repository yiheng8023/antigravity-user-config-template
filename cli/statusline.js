#!/usr/bin/env node
/**
 * Antigravity CLI 自定义状态栏渲染脚本（零依赖、跨平台）。
 * 读取 stdin 上的会话 JSON 状态并在 stdout 打印紧凑的 ANSI 状态栏；
 * 对空输入、异常 JSON 或字段缺失始终安全降级并退出 0，避免触发 CLI 连续失败禁用保护。
 */
'use strict';

const fs = require('node:fs');
const path = require('node:path');

const ANSI = {
  reset: '\x1b[0m',
  dim: '\x1b[2m',
  bold: '\x1b[1m',
  green: '\x1b[32m',
  yellow: '\x1b[33m',
  red: '\x1b[31m',
  cyan: '\x1b[36m',
  blue: '\x1b[34m',
  magenta: '\x1b[35m',
};

const STATE_BADGES = {
  idle: ['READY', ANSI.green],
  working: ['WORK', ANSI.cyan],
  tool_use: ['TOOL', ANSI.blue],
  reviewing: ['REVIEW', ANSI.yellow],
  authenticating: ['AUTH', ANSI.magenta],
  initializing: ['INIT', ANSI.dim],
  error: ['ERR', ANSI.red],
};

/**
 * 构建紧凑的上下文占用进度条。
 * @param {number} pct 占用百分比（0-100）
 * @param {boolean} narrow 是否处于窄屏模式
 * @returns {string} 带 ANSI 颜色的进度片段
 */
function formatContext(pct, narrow) {
  const clamped = Math.max(0, Math.min(100, Number.isFinite(pct) ? pct : 0));
  const color = clamped >= 80 ? ANSI.red : clamped >= 60 ? ANSI.yellow : ANSI.green;
  const pctText = `${clamped.toFixed(1)}%`;
  if (narrow) {
    return `${color}ctx:${pctText}${ANSI.reset}`;
  }
  const width = 10;
  const filled = Math.round((clamped / 100) * width);
  const bar = '█'.repeat(filled) + '░'.repeat(width - filled);
  return `${color}[${bar}] ${pctText}${ANSI.reset}`;
}

/**
 * 提取工作区目录短名，避免在状态栏暴露冗长绝对路径。
 * @param {object} data CLI 传入的状态对象
 * @returns {string} 目录基名
 */
function workspaceName(data) {
  const raw = data?.workspace?.current_dir || data?.workspace?.project_dir || data?.cwd || '';
  if (typeof raw !== 'string' || !raw.trim()) return '';
  const trimmed = raw.replace(/[\\/]+$/, '');
  return path.basename(trimmed) || trimmed;
}

function visibleColumns(part) {
  // 保守计算非 ASCII 字符的列宽，避免中日韩目录名撑出窗口。
  const plain = part.replace(/\x1b\[[0-9;]*m/g, '');
  let columns = 0;
  for (const char of plain) columns += char.codePointAt(0) < 128 ? 1 : 2;
  return columns;
}

/**
 * 渲染状态栏文本。
 * @param {object} data 解析后的状态 JSON
 * @returns {string} 单行状态栏字符串
 */
function render(data) {
  const width = Number.isFinite(data?.terminal_width) ? Math.max(1, Math.floor(data.terminal_width)) : 120;
  const narrow = width < 92;

  const stateKey = typeof data?.agent_state === 'string' ? data.agent_state : 'idle';
  const [label, stateColor] = STATE_BADGES[stateKey] || [stateKey.toUpperCase(), ANSI.dim];
  const stateBadge = `${ANSI.bold}${stateColor}${label.slice(0, width)}${ANSI.reset}`;
  const parts = [stateBadge];
  if (data?.tool_confirmation_pending === true) {
    const approval = `${ANSI.bold}${ANSI.yellow}${'APPROVE'.slice(0, width)}${ANSI.reset}`;
    parts[0] = approval;
    if (!narrow) parts.push(stateBadge);
  }

  const modelName = data?.model?.display_name || data?.model?.id;
  if (typeof modelName === 'string' && modelName.trim()) {
    const effort = data?.model?.effort ? ` (${data.model.effort})` : '';
    parts.push(`${ANSI.cyan}${modelName.trim()}${effort}${ANSI.reset}`);
  }

  const usedPct = data?.context_window?.used_percentage;
  if (typeof usedPct === 'number' && Number.isFinite(usedPct)) {
    const highCtx = Boolean(data?.exceeds_200k_tokens || data?.context_window?.exceeds_200k_tokens);
    const suffix = highCtx ? ` ${ANSI.yellow}>200k${ANSI.reset}` : '';
    parts.push(formatContext(usedPct, narrow) + suffix);
  }

  // CLI 1.6.5 起由宿主选择约束当前模型的额度桶，不按模型名猜测。
  const key = data?.model?.quota_bucket;
  const bucket = typeof key === 'string' && key && Object.hasOwn(data?.quota ?? {}, key)
    ? data.quota[key] : null;
  const fraction = bucket?.remaining_fraction;
  if (!bucket?.disabled && Number.isFinite(fraction) && fraction >= 0 && fraction <= 1) {
    const color = fraction <= 0.1 ? ANSI.red : fraction <= 0.25 ? ANSI.yellow : ANSI.dim;
    const percent = fraction > 0 && fraction < 0.01 ? '<1' : Math.round(fraction * 100);
    parts.push(`${color}quota:${percent}%${ANSI.reset}`);
  }

  const dir = workspaceName(data);
  if (dir) {
    const vcs = typeof data?.vcs?.type === 'string' && data.vcs.type ? `:${data.vcs.type}` : '';
    parts.push(`${ANSI.dim}${dir}${vcs}${ANSI.reset}`);
  }

  if (typeof data?.cycle_mode === 'string' && data.cycle_mode) {
    parts.push(`${ANSI.magenta}${data.cycle_mode}${ANSI.reset}`);
  }

  const counters = [];
  if (Array.isArray(data?.subagents)) {
    const running = data.subagents.filter((s) => s && s.status === 'running').length;
    if (running > 0) counters.push(`sub:${running}`);
  }
  if (Number.isInteger(data?.task_count) && data.task_count > 0) counters.push(`task:${data.task_count}`);
  if (Number.isInteger(data?.artifact_count) && data.artifact_count > 0) counters.push(`art:${data.artifact_count}`);
  if (Number.isInteger(data?.pending_input_count) && data.pending_input_count > 0) {
    counters.push(`${ANSI.yellow}wait:${data.pending_input_count}${ANSI.reset}`);
  }
  if (!narrow && data?.sandbox?.enabled) {
    counters.push(`${ANSI.dim}sandbox${ANSI.reset}`);
  }
  if (counters.length > 0) {
    parts.push(counters.join(' '));
  }

  const separator = ` ${ANSI.dim}│${ANSI.reset} `;
  const shown = [parts[0]];
  let remaining = width - visibleColumns(parts[0]);
  for (const part of parts.slice(1)) {
    const columns = visibleColumns(separator) + visibleColumns(part);
    if (columns <= remaining) {
      shown.push(part);
      remaining -= columns;
    }
  }
  return shown.join(separator);
}

function main() {
  let raw = '';
  try {
    raw = fs.readFileSync(0, 'utf8').trim();
  } catch (_) {
    process.stdout.write(`${ANSI.green}READY${ANSI.reset}\n`);
    return;
  }
  if (!raw) {
    process.stdout.write(`${ANSI.green}READY${ANSI.reset}\n`);
    return;
  }
  try {
    const data = JSON.parse(raw);
    if (!data || typeof data !== 'object' || Array.isArray(data)) {
      process.stdout.write(`${ANSI.green}READY${ANSI.reset}\n`);
      return;
    }
    process.stdout.write(render(data) + '\n');
  } catch (_) {
    process.stdout.write(`${ANSI.green}READY${ANSI.reset}\n`);
  }
}

if (require.main === module) {
  main();
}
module.exports = { render };
