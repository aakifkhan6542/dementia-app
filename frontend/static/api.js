/* Thin client for the backend (/api). Every call returns parsed JSON or throws an Error
   with .status and .code taken from the server's {"error": {"code", "message"}} body. */
const API = (() => {
  async function req(method, path, opts = {}) {
    let res;
    try {
      res = await fetch('/api' + path, { method, body: opts.body, headers: opts.headers });
    } catch (e) {
      const err = new Error('Cannot reach the server. Is it still running?');
      err.code = 'network';
      throw err;
    }
    let data = null;
    try { data = await res.json(); } catch (e) { /* non-JSON body */ }
    if (!res.ok) {
      const err = new Error((data && data.error && data.error.message) || ('Request failed (' + res.status + ')'));
      err.status = res.status;
      err.code = data && data.error && data.error.code;
      throw err;
    }
    return data;
  }
  const json = { 'Content-Type': 'application/json' };
  /** Frame upload headers; X-Capture-Ms is the browser time the picture was taken (optional). */
  const frameHeaders = (ms) => (ms == null ? { 'Content-Type': 'image/jpeg' } : { 'Content-Type': 'image/jpeg', 'X-Capture-Ms': String(ms) });
  const s = (id, p) => '/sessions/' + encodeURIComponent(id) + p;
  return {
    health: () => req('GET', '/health'),
    createSession: (patient) => req('POST', '/sessions', { body: JSON.stringify({ patient }), headers: json }),
    deleteSession: (id) => req('DELETE', s(id, '')),
    blinkStart: (id, context) => req('POST', s(id, '/blink/start'), context ? { body: JSON.stringify({ context }), headers: json } : {}),
    blinkFrame: (id, blob, ms) => req('POST', s(id, '/blink/frame'), { body: blob, headers: frameHeaders(ms) }),
    blinkStop: (id) => req('POST', s(id, '/blink/stop')),
    gazeStart: (id) => req('POST', s(id, '/gaze/start')),
    gazeFrame: (id, blob, ms) => req('POST', s(id, '/gaze/frame'), { body: blob, headers: frameHeaders(ms) }),
    gazeStop: (id) => req('POST', s(id, '/gaze/stop')),
    voiceSubmit: (id, wav, lang) => req('POST', s(id, '/voice' + (lang ? '?lang=' + lang : '')), { body: wav, headers: { 'Content-Type': 'audio/wav' } }),
    trends: (body) => req('POST', '/trends', { body: JSON.stringify(body), headers: json }),
    speechTasks: (lang) => req('GET', '/speech/tasks?lang=' + encodeURIComponent(lang || 'en')),
    speechSubmit: (id, task, wav, lang) => req('POST', s(id, '/speech/' + encodeURIComponent(task) + '?lang=' + encodeURIComponent(lang || 'en')), { body: wav, headers: { 'Content-Type': 'audio/wav' } }),
    speechStatus: (id, task) => req('GET', s(id, '/speech/' + encodeURIComponent(task))),
    speechAll: (id) => req('GET', s(id, '/speech')),
    voiceStatus: (id) => req('GET', s(id, '/voice')),
    qualityCheck: (id, blob) => req('POST', s(id, '/quality'), { body: blob, headers: { 'Content-Type': 'image/jpeg' } }),
    results: (id) => req('GET', s(id, '/results')),
  };
})();
