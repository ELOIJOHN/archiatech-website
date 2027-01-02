'use strict';
// Run only in the disposable n8n container, never the existing instance.
const {spawnSync} = require('node:child_process');

function invoke(label, args, timeout) {
  const result = spawnSync('n8n', args, {
    encoding: 'utf8', timeout, maxBuffer: 8 * 1024 * 1024,
    env: process.env, stdio: ['ignore', 'pipe', 'pipe'],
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
  return result.stdout;
}

function extractExecution(raw) {
  const lines = raw.split('\n');
  // --rawOutput is normally JSON; accept surrounding non-JSON startup logs.
  for (let i = 0; i < lines.length; i++) {
    if (!lines[i].trimStart().startsWith('{')) continue;
    for (let j = lines.length - 1; j >= i; j--) {
      if (!lines[j].trimEnd().endsWith('}')) continue;
      try {
        const value = JSON.parse(lines.slice(i, j + 1).join('\n'));
        if (value?.data?.resultData?.runData || value?.resultData?.runData) return value;
      } catch (_) {}
    }
  }
  throw new Error('EXECUTION_JSON_NOT_FOUND');
}
function validate(raw) {
  const execution = extractExecution(raw);
  const result = execution.data?.resultData || execution.resultData;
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
