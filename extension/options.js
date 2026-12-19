// Settings page logic (kept out of options.html; MV3 disallows inline script under a strict CSP).
const $ = (id) => document.getElementById(id);
chrome.storage.local.get(['provider', 'mode']).then((s) => {
  if (s.provider) $('provider').value = s.provider;
  $('mode').value = s.mode || 'auto';
});
$('save').onclick = async () => {
  await chrome.storage.local.set({
    provider: $('provider').value.trim() || 'ChatGPT',
    mode: $('mode').value === 'review' ? 'review' : 'auto',
  });
  $('status').textContent = 'Saved.';
};
