/* SnapDoc standalone adapter.
   Inside Claude, the page gets AI, file saving and read-aloud from Claude itself.
   In this installable copy, the same features come from:
   - AI: the Claude API, called from this device with your own key (Backup & settings)
   - Saving files: the share sheet on phones, a normal download on computers
   - Read aloud: the browser's built-in voice */
window.__STANDALONE = true;
(function () {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const b64 = b => new Promise((res, rej) => { const fr = new FileReader(); fr.onload = () => res(String(fr.result).split(',')[1]); fr.onerror = rej; fr.readAsDataURL(b); });
  const key = () => { try { return localStorage.getItem('snapdoc.apikey') || ''; } catch (e) { return ''; } };
  const MODELS = { quick: 'claude-haiku-5-5', default: 'claude-sonnet-5-5', complex: 'claude-sonnet-5-5' };

  async function sample(input, opts = {}) {
    const k = key();
    if (!k) throw { code: 'no_key', message: 'No API key yet' };
    if (!navigator.onLine) throw { code: 'offline', message: 'Offline' };
    const messages = (typeof input === 'string' ? [{ role: 'user', content: input }] : input.map(m => ({ role: m.role, content: m.content })));
    if (opts.images && opts.images.length) {
      const last = messages[messages.length - 1];
      const imgs = await Promise.all(opts.images.map(async b => ({ type: 'image', source: { type: 'base64', media_type: b.type || 'image/jpeg', data: await b64(b) } })));
      last.content = [...imgs, { type: 'text', text: String(last.content) }];
    }
    const stream = typeof opts.onText === 'function';
    let r;
    try {
      r = await fetch('https://api.anthropic.com/v1/messages', {
        method: 'POST', signal: opts.signal,
        headers: { 'content-type': 'application/json', 'x-api-key': k, 'anthropic-version': '2023-06-01', 'anthropic-dangerous-direct-browser-access': 'true' },
        body: JSON.stringify({ model: MODELS[opts.modelTier] || MODELS.default, max_tokens: 4096, messages, stream })
      });
    } catch (e) { if (e && e.name === 'AbortError') throw e; throw { code: 'offline', message: String(e) }; }
    if (!r.ok) {
      const c = r.status === 401 || r.status === 403 ? 'not_granted' : r.status === 429 || r.status === 529 ? 'rate_limited' : 'upstream_error';
      throw { code: c, message: await r.text().catch(() => '') };
    }
    if (!stream) {
      const j = await r.json();
      return { text: (j.content || []).filter(x => x.type === 'text').map(x => x.text).join(''), truncated: j.stop_reason === 'max_tokens' };
    }
    const rd = r.body.getReader(), dec = new TextDecoder();
    let buf = '', text = '', stop = '';
    for (;;) {
      const { done, value } = await rd.read();
      if (done) break;
      buf += dec.decode(value, { stream: true }).replace(/\r\n/g, '\n');
      let i;
      while ((i = buf.indexOf('\n\n')) >= 0) {
        const ev = buf.slice(0, i); buf = buf.slice(i + 2);
        const line = ev.split('\n').find(l => l.startsWith('data:'));
        if (!line) continue;
        let j; try { j = JSON.parse(line.slice(5)); } catch (e) { continue; }
        if (j.type === 'content_block_delta' && j.delta && j.delta.type === 'text_delta') { text += j.delta.text; opts.onText({ text, delta: j.delta.text }); }
        else if (j.type === 'message_delta' && j.delta) stop = j.delta.stop_reason || stop;
        else if (j.type === 'error') throw { code: j.error && j.error.type === 'overloaded_error' ? 'rate_limited' : 'upstream_error', message: j.error && j.error.message };
      }
    }
    return { text, truncated: stop === 'max_tokens' };
  }
  sample.json = async (input, opts) => { const r = await sample(input, opts), m = r.text.match(/\{[\s\S]*\}/); if (!m) throw new Error('No JSON in the answer'); return JSON.parse(m[0]); };
  sample.limits = async () => ({ images: true });

  const mobile = /iPhone|iPad|iPod|Android/i.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  function plainDownload(blob, filename) {
    const u = URL.createObjectURL(blob), a = document.createElement('a');
    a.href = u; a.download = filename; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(u), 60000);
  }
  const downloads = {
    save: async ({ filename, data }) => {
      const blob = data instanceof Blob ? data : new Blob([String(data)], { type: 'text/plain;charset=utf-8' });
      const file = new File([blob], filename, { type: blob.type || 'application/octet-stream' });
      if (mobile && navigator.canShare && navigator.canShare({ files: [file] })) {
        try { await navigator.share({ files: [file], title: filename }); return { saved: true }; }
        catch (e) {
          if (e && e.name === 'AbortError') throw { code: 'declined' };
          // the share sheet needs a fresh tap after long work: ask for one
          return new Promise((res, rej) => {
            openSheet(`<h3>Your file is ready</h3><p class="sub">${esc(filename)}</p><div class="acts"><button class="pill ghost" id="shDl">Download</button><button class="pill" id="shGo">Save or share</button></div>`, b => {
              b.querySelector('#shGo').onclick = () => navigator.share({ files: [file], title: filename }).then(() => { closeSheet(); res({ saved: true }); }, er => { if (er && er.name === 'AbortError') return; closeSheet(); plainDownload(blob, filename); res({ saved: true }); });
              b.querySelector('#shDl').onclick = () => { closeSheet(); plainDownload(blob, filename); res({ saved: true }); };
            });
          });
        }
      }
      plainDownload(blob, filename);
      return { saved: true };
    }
  };

  const tts = ('speechSynthesis' in window) ? {
    speak: x => new Promise((res, rej) => {
      const lines = Array.isArray(x) ? x.map(l => l.text) : [String(x)];
      speechSynthesis.cancel(); let i = 0;
      const next = () => {
        if (i >= lines.length) return res();
        const u = new SpeechSynthesisUtterance(lines[i++]);
        u.onend = next;
        u.onerror = e => rej({ code: e.error === 'interrupted' || e.error === 'canceled' ? 'viewer_stopped' : 'upstream_error' });
        speechSynthesis.speak(u);
      };
      next();
    }),
    stop: () => speechSynthesis.cancel(), onState() {}, setRate() {}
  } : null;

  const caps = { sample, downloads, tts };
  if (!window.claude) window.claude = { use: async n => { await sleep(0); return caps[n] || null; } };

  if ('serviceWorker' in navigator && /^https?:$/.test(location.protocol)) addEventListener('load', () => navigator.serviceWorker.register('sw.js').catch(() => {}));
  if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {});
})();
