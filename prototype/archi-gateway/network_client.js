'use strict';
const fs = require('node:fs');
const https = require('node:https');
const net = require('node:net');
const relayHost = process.env.ARCHI_RELAY_HOST === 'archi-staging-relay' ? 'archi-staging-relay' : 'archi-lab-relay';
const ca = process.argv[2] === 'outside' ? undefined : fs.readFileSync('/client/ca.crt');

function call(message, token, options = {}) {
  const body = JSON.stringify({message});
  return new Promise((resolve, reject) => {
    const headers = {'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body)};
    if (token) headers.Authorization = 'Bearer ' + token;
    const req = https.request({
      hostname: relayHost, port: 18443, path: '/v1/chat',
      method: 'POST', ca, rejectUnauthorized: true, agent: false,
      minVersion: 'TLSv1.2', headers, ...options,
    }, res => {
      let raw = '';
      res.setEncoding('utf8');
      res.on('data', chunk => {
        raw += chunk;
        if (raw.length > 8192) req.destroy(new Error('oversize'));
      });
      res.on('error', reject);
      res.on('end', () => {
        try { resolve({status: res.statusCode, data: JSON.parse(raw)}); }
        catch (err) { reject(err); }
      });
    });
    const timer = setTimeout(() => req.destroy(new Error('timeout')), 42000);
    req.once('close', () => clearTimeout(timer));
    req.on('error', reject);
    req.end(body);
  });
}
function check(label, ok) {
  console.log(label + ' : ' + (ok ? 'OK' : 'ECHEC'));
  if (!ok) process.exitCode = 1;
}
async function denyTLS(label, options, codes) {
  try {
    await call('test sans secret', null, options);
    check(label, false);
  } catch (e) {
    check(label, codes.includes(e.code));
  }
}
async function inside() {
  const token = fs.readFileSync('/client/token', 'utf8').trim();
  await denyTLS('Certificat non approuve refuse', {ca: undefined},
    ['UNABLE_TO_VERIFY_LEAF_SIGNATURE', 'UNABLE_TO_GET_ISSUER_CERT_LOCALLY', 'SELF_SIGNED_CERT_IN_CHAIN', 'DEPTH_ZERO_SELF_SIGNED_CERT']);
  await denyTLS('Nom du certificat incorrect refuse', {servername: 'wrong.invalid'},
    ['ERR_TLS_CERT_ALTNAME_INVALID']);
  const denied = await call('test sans jeton', null);
  check('Sans jeton HTTP 401', denied.status === 401);
  const price = await call('Combien coûte AutoFlow ?', token);
  check('Tarif HTTP 200', price.status === 200 && price.data.reply.includes("Seul l'audit est gratuit") &&
    price.data.reply.includes('prestations sont sur devis'));
  const excel = await call('Je perds du temps à relancer mes devis Excel.', token);
  check('Ollama HTTP 200', excel.status === 200 && excel.data.reply.startsWith('AutoFlow peut'));
  if (excel.status === 200) console.log('Archi : ' + excel.data.reply);
}
function outside(ip) {
  return new Promise(resolve => {
    const socket = net.createConnection({host: ip, port: 18443});
    let settled = false;
    const finish = ok => { if (settled) return; settled = true; socket.destroy(); check('Acces depuis le bridge exterieur bloque', ok); resolve(); };
    socket.once('connect', () => finish(false));
    socket.once('error', err => finish(['ETIMEDOUT', 'ECONNREFUSED', 'EHOSTUNREACH', 'ENETUNREACH'].includes(err.code)));
    socket.setTimeout(3000, () => finish(true));
  });
}
(async () => {
  if (process.argv[2] === 'outside') await outside(process.argv[3]);
  else await inside();
})().catch(err => { console.error('Test echoue : ' + (err.code || err.name)); process.exitCode = 1; });
