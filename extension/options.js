// Settings page logic (kept out of options.html; MV3 disallows inline script under a strict CSP).
const $ = (id) => document.getElementById(id);
chrome.storage.local.get(['base', 'token', 'provider', 'mode']).then((s) => {
  if (s.base) $('base').value = s.base;
  if (s.token) $('token').value = s.token;
  if (s.provider) $('provider').value = s.provider;
  $('mode').value = s.mode || 'auto';
});
$('save').onclick = async () => {
  await chrome.storage.local.set({
    base: $('base').value.trim() || 'http://127.0.0.1:8765',
    token: $('token').value.trim(),
    provider: $('provider').value.trim() || 'ChatGPT',
    mode: $('mode').value === 'review' ? 'review' : 'auto',
  });
  $('status').textContent = 'Saved.';
};
