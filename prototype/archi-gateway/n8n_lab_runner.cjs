'use strict';
// Run only in the disposable n8n container, never the existing instance.
const {spawnSync} = require('node:child_process');

function invoke(label, args, timeout) {
  const result = spawnSync('n8n', args, {
    encoding: 'utf8', timeout, maxBuffer: 8 * 1024 * 1024,
    env: {...process.env, N8N_LOG_LEVEL: 'info', N8N_LOG_OUTPUT: 'console'},
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  const ok = result.status === 0 && !result.error;
  console.log(label + ' : ' + (ok ? 'OK' : 'ECHEC'));
  if (!ok) {
    // Never print raw CLI output: failed requests may contain auth headers.
    const diagnostic = (result.stdout || '') + (result.stderr || '');
    const reasons = [
      ['certificat TLS', /self.signed|unable.to.verify|certificate|CERT_/i],
      ['SSRF ou IP privee', /restricted IP|restricted hostname|SSRF/i],
      ['identifiants', /credential|unauthorized|401/i],
      ['memoire', /heap out of memory/i],
      ['delai depasse', /ETIMEDOUT|timeout/i],
    ];
    const reason = reasons.find(([, re]) => re.test(diagnostic));
    if (reason) console.log('Categorie : ' + reason[0]);
    throw new Error('CLI_STAGE_FAILED');
  }
  // The CLI may emit its result on either stream. Never echo either stream.
  return {stdout: result.stdout || '', stderr: result.stderr || ''};
}

function locateResult(value, depth = 0) {
  if (!value || typeof value !== 'object' || depth > 4) return null;
  if (value.resultData && typeof value.resultData.runData === 'object') return value.resultData;
  // Some CLI logger/serialization wrappers put the execution in data/message.
  for (const key of ['data', 'execution', 'message', 'result']) {
    const child = value[key];
    if (typeof child === 'string') {
      try {
        const found = locateResult(JSON.parse(child), depth + 1);
        if (found) return found;
      } catch (_) {}
    } else {
      const found = locateResult(child, depth + 1);
      if (found) return found;
    }
  }
  return null;
}
function extractExecution(raw) {
  const streams = typeof raw === 'string' ? [raw] : [raw.stdout || '', raw.stderr || ''];
  function attempt(text) {
    try {
      const value = JSON.parse(text);
      if (locateResult(value)) return value;
    } catch (_) {}
    return null;
  }
  for (const stream of streams) {
    // Remove terminal color sequences; never print the underlying output.
    const clean = stream.replace(/\x1b\[[0-?]*[ -/]*[@-~]/g, '');
    const full = attempt(clean);
    if (full) return full;
    // Search balanced JSON objects, supporting timestamps or logger prefixes.
    // The scan is bounded by spawnSync's maxBuffer and candidate limit.
    let index = 0, candidates = 0;
    while ((index = clean.indexOf('{', index)) !== -1 && candidates++ < 512) {
      let depth = 0, quoted = false, escaped = false, end = -1;
      for (let i = index; i < clean.length; i++) {
        const c = clean[i];
        if (quoted) {
          if (escaped) escaped = false;
          else if (c === '\\') escaped = true;
          else if (c === '"') quoted = false;
          continue;
        }
        if (c === '"') quoted = true;
        else if (c === '{') depth++;
        else if (c === '}' && --depth === 0) { end = i; break; }
      }
      if (end !== -1) {
        const value = attempt(clean.slice(index, end + 1));
        if (value) return value;
        index = end + 1;
      } else index++;
    }
  }
  // Structural diagnostic only, to distinguish a silent CLI from a shape mismatch.
  const length = streams.reduce((sum, stream) => sum + stream.length, 0);
  const marker = streams.some(stream => stream.includes('runData'));
  console.log('Diagnostic CLI : ' + length + ' caracteres ; marqueur runData=' + marker);
  throw new Error('EXECUTION_JSON_NOT_FOUND');
}
function validate(raw) {
  const execution = extractExecution(raw);
  const result = locateResult(execution);
  if (result.error) throw new Error('WORKFLOW_EXECUTION_FAILED');
  function reply(node) {
    const item = result.runData[node]?.[0]?.data?.main?.[0]?.[0]?.json;
    if (!item || typeof item.reply !== 'string' ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(item.requestId)) {
      throw new Error('INVALID_GATEWAY_RESPONSE');
    }
    return item.reply;
  }
  const price = reply('Verifier tarif');
  const excel = reply('Verifier Ollama');
  if (!price.includes("Seul l'audit est gratuit") || !price.includes('prestations sont sur devis'))
    throw new Error('PRICE_CHECK_FAILED');
  if (!excel.startsWith('AutoFlow peut') || !excel.includes('audit gratuit') ||
      !excel.includes('?')) throw new Error('MODEL_CHECK_FAILED');
  console.log('Workflow n8n : tarif et Ollama valides');
  console.log('Archi : ' + excel);
  return true;
}
if (require.main === module) {
  try {
    invoke('Import credential temporaire', ['import:credentials', '--input=/client/credentials.json'], 120000);
    invoke('Import workflow inactif', ['import:workflow', '--input=/client/workflow.json'], 120000);
    const raw = invoke('Execution workflow', ['execute', '--id=archiLabFlow0001', '--rawOutput'], 120000);
    validate(raw);
  } catch (error) {
    console.error('Test n8n non valide : ' + error.message);
    process.exitCode = 1;
  }
}
module.exports = {extractExecution, validate};
