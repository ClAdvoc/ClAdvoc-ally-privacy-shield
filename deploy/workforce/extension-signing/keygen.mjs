// One-time: generate the extension's signing keypair and derive its deterministic Chrome ID.
// The PRIVATE key (ally-shield.pem) is the extension's identity — it is gitignored and must be
// kept by the owner (losing it changes the extension ID). This script writes:
//   ally-shield.pem     private key (PKCS8 PEM)        -- SECRET, gitignored, do not commit
//   manifest-key.b64    base64 of the DER SPKI pubkey  -- goes in manifest.json "key"
//   extension-id.txt    the stable 32-char extension ID
// Run: node keygen.mjs   (idempotent guard: refuses to overwrite an existing private key)
import { generateKeyPairSync, createHash } from 'node:crypto';
import { writeFileSync, existsSync } from 'node:fs';

const DIR = new URL('.', import.meta.url).pathname;
if (existsSync(DIR + 'ally-shield.pem')) {
  console.error('ally-shield.pem already exists — refusing to overwrite the extension identity.');
  process.exit(2);
}
const { publicKey, privateKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
const der = publicKey.export({ type: 'spki', format: 'der' });           // DER SubjectPublicKeyInfo
const pem = privateKey.export({ type: 'pkcs8', format: 'pem' });
const keyB64 = der.toString('base64');                                    // manifest.json "key"
const digest = createHash('sha256').update(der).digest();                // Chrome ID source
const extId = [...digest.subarray(0, 16)]
  .map((b) => b.toString(16).padStart(2, '0')).join('')                  // 32 hex nibbles
  .split('').map((c) => String.fromCharCode(97 + parseInt(c, 16))).join(''); // -> a..p
writeFileSync(DIR + 'ally-shield.pem', pem, { mode: 0o600 });
writeFileSync(DIR + 'manifest-key.b64', keyB64 + '\n');
writeFileSync(DIR + 'extension-id.txt', extId + '\n');
console.log('EXTID=' + extId);
console.log('KEYB64_LEN=' + keyB64.length);
