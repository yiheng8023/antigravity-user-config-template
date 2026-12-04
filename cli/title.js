#!/usr/bin/env node
/**
 * Antigravity CLI 动态终端窗口标题脚本（零依赖、跨平台）。
 * 官方约定窗口标题不解析 ANSI 转义码，因此输出必须为单行纯净文本（去除控制字符并限制长度）。
 */
'use strict';

const fs = require('node:fs');
const path = require('node:path');

const STATE_ICONS = {
  idle: 'READY',
  working: 'RUN',
  tool_use: 'TOOL',
  reviewing: 'WAIT',
  authenticating: 'AUTH',
  initializing: 'INIT',
  error: 'ERR',
};

/**
 * 清理控制字符与 ANSI 转义序列，确保输出纯正单行文本。
 * @param {string} value 原始字符串
 * @returns {string} 清洗后的单行文本
 */
function sanitizePlain(value) {
  if (typeof value !== 'string') return '';
  return value
    .replace(/\x1b\[[0-9;]*[A-Za-z]/g, '')
    .replace(/[\x00-\x1f\x7f]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * 组装简洁单行终端标题。
 * @param {object} data CLI 传入的状态对象
 * @returns {string} 单行纯文本标题
 */
function formatTitle(data) {
  const stateKey = typeof data?.agent_state === 'string' ? data.agent_state : 'idle';
  const state = data?.tool_confirmation_pending === true
    ? 'APPROVE'
    : (STATE_ICONS[stateKey] || sanitizePlain(stateKey).toUpperCase() || 'READY');

  const rawDir = data?.workspace?.current_dir || data?.workspace?.project_dir || data?.cwd || '';
  const dir = sanitizePlain(path.basename(String(rawDir).replace(/[\\/]+$/, '')));
  const conv = sanitizePlain(data?.conversation_title || '');
  const model = sanitizePlain(data?.model?.display_name || data?.model?.id || '');

  const tail = conv || model;
  const segments = [`[${state}]`];
  if (dir) segments.push(dir);
  if (tail) segments.push(`- ${tail}`);

  const full = sanitizePlain(segments.join(' '));
  return full.length > 80 ? full.slice(0, 77) + '...' : (full || 'Antigravity');
}

function main() {
  let raw = '';
  try {
    raw = fs.readFileSync(0, 'utf8').trim();
  } catch (_) {
    process.stdout.write('Antigravity\n');
    return;
  }
  if (!raw) {
    process.stdout.write('Antigravity\n');
    return;
  }
  try {
    const data = JSON.parse(raw);
    if (!data || typeof data !== 'object' || Array.isArray(data)) {
      process.stdout.write('Antigravity\n');
      return;
    }
    process.stdout.write(formatTitle(data) + '\n');
  } catch (_) {
    process.stdout.write('Antigravity\n');
  }
}

if (require.main === module) {
  main();
}
module.exports = { formatTitle, sanitizePlain };
