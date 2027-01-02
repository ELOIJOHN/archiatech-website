'use strict';
// Temporary TLS transport only; HTTP/auth/rules are owned by the host gateway.
const fs = require('node:fs');
const tls = require('node:tls');
const net = require('node:net');
const server = tls.createServer({
  key: fs.readFileSync('/relay/server.key'),
  cert: fs.readFileSync('/relay/server.crt'),
  minVersion: 'TLSv1.2',
  handshakeTimeout: 5000,
}, client => {
  const backend = net.createConnection('/socket/gateway.sock');
  const deadline = setTimeout(() => { client.destroy(); backend.destroy(); }, 45000);
  client.on('close', () => { clearTimeout(deadline); backend.destroy(); });
  client.on('error', () => backend.destroy());
  backend.on('error', () => client.destroy());
  client.pipe(backend);
  backend.pipe(client);
});
server.maxConnections = 4;
server.on('tlsClientError', () => {});
server.on('error', () => { console.error('Relay startup failed'); process.exit(1); });
// This is the isolated container's IP space, never a published host port.
server.listen(18443, '0.0.0.0', () => console.log('Relay TLS ready'));
