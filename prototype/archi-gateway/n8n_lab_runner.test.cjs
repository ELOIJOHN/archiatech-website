'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const {extractExecution, validate} = require('./n8n_lab_runner.cjs');
const validId = 'c0f80e06-1234-4d4a-9b22-123456789abc';
function fixture(price = "Seul l'audit est gratuit ; les prestations sont sur devis.",
                 excel = "AutoFlow peut automatiser. Audit gratuit.", requestId = validId) {
  function node(reply) { return [{data:{main:[[{json:{reply, requestId}}]]}}]; }
  return {data:{resultData:{runData: {
    'Verifier tarif': node(price),
    'Verifier Ollama': node(excel),
  }}}};
}
test('parse CLI JSON surrounded by startup logs', () => {
  const x = fixture();
  assert.deepEqual(extractExecution('Startup\n' + JSON.stringify(x,null,2) + '\nDone'), x);
});
test('accept valid workflow result', () => {
  assert.equal(validate(JSON.stringify(fixture(undefined,
    "AutoFlow peut vous aider ; audit gratuit. Quels outils utilisez-vous ?"))), true);
});
test('reject incorrect price', () => {
  assert.throws(() => validate(JSON.stringify(fixture("AutoFlow gratuit"))), /PRICE_CHECK_FAILED/);
});
test('reject incomplete qualification', () => {
  assert.throws(() => validate(JSON.stringify(fixture())), /MODEL_CHECK_FAILED/);
});
test('reject missing or invalid execution identifier', () => {
  assert.throws(() => validate(JSON.stringify(fixture(undefined,undefined,'bad'))), /INVALID_GATEWAY_RESPONSE/);
});
test('workflow remains inactive and uses fixed HTTPS endpoint and credential references', () => {
  const workflow = JSON.parse(fs.readFileSync(require('node:path').join(__dirname, 'n8n_workflow.json')));
  assert.equal(workflow.active, false);
  assert.equal(workflow.nodes.length, 3);
  assert.equal(workflow.nodes[0].type, 'n8n-nodes-base.manualTrigger');
  for (const n of workflow.nodes.slice(1)) {
    assert.equal(n.parameters.url, 'https://archi-lab-relay:18443/v1/chat');
    assert.equal(n.parameters.method, 'POST');
    assert.equal(n.parameters.options?.allowUnauthorizedCerts, undefined);
    assert.equal(n.credentials.httpHeaderAuth.id, 'archiLabHeader01');
    assert.equal(n.parameters.options.redirect.redirect.followRedirects, false);
    assert.equal(Object.keys(JSON.parse(n.parameters.jsonBody)).join(), 'message');
  }
  assert.equal(JSON.stringify(workflow).includes('Bearer '), false);
});

test('parse execution from stderr with log prefix', () => {
  const x = fixture();
  assert.deepEqual(extractExecution({stdout: 'startup', stderr: 'INFO: ' + JSON.stringify(x)}), x);
});
test('parse logger JSON wrapper', () => {
  const x = fixture();
  const wrapped = {message: JSON.stringify(x)};
  assert.deepEqual(extractExecution(JSON.stringify(wrapped)), wrapped);
});
test('reject silent CLI output without success claim', () => {
  assert.throws(() => extractExecution({stdout:'', stderr:''}), /EXECUTION_JSON_NOT_FOUND/);
});
