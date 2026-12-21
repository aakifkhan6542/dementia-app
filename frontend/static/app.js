/* App logic: state, storage, routing, the three live tests, tour, dialogs. Rendering lives in views.js. */
const VOICE_SECONDS = 55;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const store = {
  get(k, d) { try { const v = localStorage.getItem('dapp.' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('dapp.' + k, JSON.stringify(v)); } catch (e) { /* storage blocked: ignore */ } },
  del(k) { try { localStorage.removeItem('dapp.' + k); } catch (e) { /* ignore */ } },
};
const nowText = () => new Date().toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });

function newCi() {
  return {
    step: 0, sid: null, token: 0, rec: null, glasses: store.get('glasses', null),
    room: { state: 'idle', items: [], pass: false, err: '' },
    consent: false,
    pblink: { on: false, err: '' },
    gaze: { phase: 'idle', st: null, res: null, err: '', skipped: false },
    voice: { phase: 'idle', t: 0, total: VOICE_SECONDS, level: 0, step: '', pct: 0, res: null, err: '', skipped: false },
    sp: { active: null, tasks: { picture_b: spNew(), fluency: spNew(), recall: spNew() } },
    done: { loading: false, err: '' },
  };
}
function spNew() { return { phase: 'idle', t: 0, total: 0, min: 10, level: 0, res: null, err: '', skipped: false, stop: false }; }
/* Task lengths come from the server (GET /api/speech/tasks); these are only used if that call fails. */
const SP_FALLBACK = { picture_b: { duration_s: 55, min_s: 10 }, fluency: { duration_s: 60, min_s: 10 }, recall: { duration_s: 60, min_s: 10 } };
const spDefs = {};
const spDef = (id) => Object.assign({}, SP_FALLBACK[id], (spDefs[Lang.get()] || {})[id]);
async function spLoadDefs() {
  const l = Lang.get();
  if (spDefs[l]) return;
  try { spDefs[l] = (await API.speechTasks(l)).tasks; } catch (e) { /* keep the fallback lengths */ }
}
const last = store.get('last', null);
const S = {
  view: 'home', rtab: 'overview', profile: store.get('profile', null), history: store.get('history', []),
  results: null, lastResults: last ? last.results : null, lastWhen: last ? last.when : '',
  settings: store.get('settings', {}), health: null, ci: newCi(), tourI: 0, tourOn: false, afterProfile: null,
};
S.trend = null;
if (store.get('size', 'n') === 'l') document.documentElement.classList.add('large');

const VIEWS = { home: viewHome, checkin: viewCheckin, results: viewResults, history: viewHistory, reports: viewReports, help: viewHelp, settings: viewSettings };

/* ---------------- rendering ---------------- */
function render() {
  const y = window.scrollY;
  renderShell();
  $('#page').innerHTML = (VIEWS[S.view] || viewHome)();
  if (Capture.active()) Capture.attach($('#page'));
  window.scrollTo(0, y);
}
function go(v) {
  if (!VIEWS[v]) v = 'home';
  if (S.view === 'checkin' && v !== 'checkin') ciReset();
  if (v !== 'checkin') Say.stop();
  S.view = v;
  if (location.hash !== '#/' + v) history.replaceState(null, '', '#/' + v);
  render();
  window.scrollTo(0, 0);
}
let toastT;
function toast(msg) { const t = $('#toast'); t.textContent = msg; t.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('on'), 2800); }
function modal(html, wide) {
  const d = $('#dlg');
  d.className = 'dlg' + (wide ? ' wide' : '');
  d.innerHTML = html + `<button class="x" data-act="close" aria-label="Close">${ic('x')}</button>`;
  $('#ov').hidden = false;
  const f = d.querySelector('input,button.primary,button');
  if (f) f.focus();
}
function closeModal() { $('#ov').hidden = true; $('#dlg').innerHTML = ''; }

/* ---------------- check-in plumbing ---------------- */
function ciAbort() {
  const c = S.ci;
  c.token++;
  if (c.rec) { try { c.rec.cancel(); } catch (e) { /* ignore */ } c.rec = null; }
  c.pblink.on = false;
  if (c.gaze.phase === 'running') c.gaze.phase = 'idle';
  if (['count', 'rec', 'upload', 'proc'].includes(c.voice.phase)) c.voice.phase = 'idle';
  SP_IDS.forEach((id) => { if (SP_RUNNING.includes(c.sp.tasks[id].phase)) c.sp.tasks[id].phase = 'idle'; });
  c.sp.active = null;
}
function ciReset() {
  const sid = S.ci.sid;
  Say.stop();
  ciAbort();
  Capture.stop();
  if (sid) API.deleteSession(sid).catch(() => {});
  S.ci = newCi();
}
async function ensureSession() {
  const c = S.ci;
  if (c.sid) return c.sid;
  const p = S.profile;
  const patient = p ? { name: p.name, age: p.age ? Number(p.age) : undefined } : {};
  patient.language = Lang.get();
  patient.consent = S.ci.consent === true;
  if (c.glasses !== null) patient.glasses = c.glasses === true;
  const r = await API.createSession(patient);
  c.sid = r.session_id;
  return c.sid;
}
function stepSay() {
  const k = CI_STEPS[S.ci.step][0];
  const key = { start: 'hello', room: 'room_intro', gaze: 'gaze_instr', voice: 'voice_instr', speech: 'lang_intro' }[k];
  if (key) Say.say(key, { name: S.profile ? S.profile.name.split(/\s+/)[0] : '' });
}
function ciGo(step) {
  const c = S.ci;
  c.step = Math.max(0, Math.min(CI_STEPS.length - 1, step));
  render();
  window.scrollTo(0, 0);
  if (CI_STEPS[c.step][0] === 'done') { Say.stop(); ciFinish(); } else stepSay();
  if (CI_STEPS[c.step][0] === 'speech') spLoadDefs();
}
async function ciFinish() {
  const c = S.ci, d = c.done;
  d.loading = true; d.err = ''; S.results = null; render();
  try {
    const sid = await ensureSession();
    await spWait(sid);
    const R = await API.results(sid);
    S.results = R; S.lastResults = R; S.lastWhen = nowText();
    const slim = JSON.parse(JSON.stringify(R));     // the transcript is not kept in the browser's storage
    if (slim.speech && slim.speech.tasks) Object.values(slim.speech.tasks).forEach((x) => { delete x.transcript; });
    store.set('last', { results: slim, when: S.lastWhen });
    if (R.overall.available) {
      S.history.unshift({ when: S.lastWhen, name: S.profile ? S.profile.name : '', score: R.overall.score, level: R.overall.level, eye: R.eye.score, gaze: R.gaze.score, voice: R.voice.score, rec: makeRec(R) });
      S.history = S.history.slice(0, 50);
      store.set('history', S.history);
      loadTrend();
    }
  } catch (e) { d.err = e.message; }
  d.loading = false;
  Capture.stop();
  if (S.view === 'checkin') { render(); if (S.results && S.results.overall.available) Say.say(isUnclear(S.results) ? 'fin_unclear' : 'fin_ok'); }
}

/* ---- own-baseline comparison ----
   The history lives on this device, so the browser sends the earlier check-ins to POST /api/trends
   (stateless; nothing is kept on the server). Only check-ins saved with a "rec" can be compared. */
function makeRec(R) {
  const m = {}, put = (k, v) => { if (typeof v === 'number' && isFinite(v)) m[k] = v; };
  const sp = (R.speech && R.speech.tasks) || {}, good = (id) => (sp[id] && sp[id].status === 'done' && sp[id].reliable ? sp[id] : null);
  if (R.overall.available) put('overall', R.overall.score);
  if (R.eye.available) { put('eye', R.eye.score); put('blink_rate', R.eye.blink_rate); put('eye_openness', R.eye.openness_pct); }
  if (R.gaze.available) { put('gaze', R.gaze.score); put('reaction_time', R.gaze.avg_reaction_time); put('gaze_accuracy', R.gaze.accuracy); put('saccade_speed', R.gaze.avg_saccade_speed); }
  if (R.voice.available) put('voice', R.voice.score);
  if (good('picture_a')) { put('picture_a_pct', sp.picture_a.units.pct); put('speech_rate', sp.picture_a.features.words_per_min); }
  if (good('picture_b')) put('picture_b_pct', sp.picture_b.units.pct);
  if (good('fluency')) put('animals', sp.fluency.features.animals_unique);
  if (good('recall')) put('recall_pct', sp.recall.units.pct);
  return {
    name: S.profile ? S.profile.name : '', glasses: !!S.ci.glasses, language: Lang.get(),
    blink_context: R.eye && R.eye.available ? R.eye.context || null : null,
    certainty: R.certainty ? R.certainty.level : 'ok', metrics: m,
  };
}
async function loadTrend() {
  const latest = S.history[0];
  S.trend = null;
  if (!latest || !latest.rec) return;
  try {
    const prev = S.history.slice(1).filter((h) => h.rec).map((h) => Object.assign({ when: h.when }, h.rec));
    const data = await API.trends({ current: Object.assign({ when: latest.when }, latest.rec), history: prev });
    S.trend = { when: latest.when, data };
  } catch (e) { S.trend = null; }                 // the comparison is optional; the result itself does not depend on it
  if (['results', 'history', 'home', 'reports'].includes(S.view) || (S.view === 'checkin' && S.ci.step === CI_STEPS.length - 1)) render();
}

/* The recording from the voice step is transcribed in the background; wait for it (at most about 3 minutes). */
async function spWait(sid) {
  const tok = S.ci.token;
  for (let n = 0; n < 120 && S.ci.token === tok; n++) {
    let all;
    try { all = (await API.speechAll(sid)).tasks; } catch (e) { return; }
    if (!Object.values(all).some((x) => x.status === 'processing')) return;
    await sleep(1500);
  }
}

/* set-up step: permission + room checks */
async function roomRun() {
  const c = S.ci, r = c.room, tok = c.token;
  r.err = ''; r.state = 'run'; r.pass = false;
  const mk = (icon, title) => ({ icon, title, msg: 'm_checking', ok: null });
  r.items = [mk('eye', 'it_camera'), mk('sun', 'it_light'), mk('users', 'it_face'), mk('sun', 'it_glare'), mk('mic', 'it_sound'), mk('gear', 'it_server')];
  r.items[0].msg = 'm_cam_wait';
  try { await Capture.start(); } catch (e) {
    r.state = 'idle';
    r.err = e && e.name === 'NotAllowedError' ? t('e_blocked') : (e && e.name === 'NotFoundError' ? t('e_nodev') : (e.message || t('m_cam_bad')));
    render(); return;
  }
  render();
  await sleep(900);
  if (tok !== c.token) return;
  const [cam, light, face, glare, sound, server] = r.items;
  cam.ok = Capture.active(); cam.msg = cam.ok ? 'm_cam_ok' : 'm_cam_bad';
  /* picture check on the server (3 frames); if it cannot run, fall back to a simple brightness test */
  let checks = [];
  try {
    await ensureSession();
    for (let i = 0; i < 3; i++) { checks.push(await API.qualityCheck(c.sid, await Capture.grabFrame())); await sleep(300); }
  } catch (e) { checks = []; }
  if (tok !== c.token) return;
  if (checks.length) {
    const cnt = (code) => checks.filter((x) => x.issues.includes(code)).length;
    const seen = checks.filter((x) => x.face_found).length >= 2;
    face.ok = seen; face.msg = seen ? 'm_face_ok' : 'm_face_no';
    const dark = cnt('dark') >= 2, bright = cnt('bright') >= 2;
    light.ok = !dark && !bright; light.msg = dark ? 'm_light_dark' : bright ? 'm_light_bright' : 'm_light_ok';
    if (seen) { const gl = cnt('glare') >= 2; glare.ok = !gl; glare.msg = gl ? 'm_glare_bad' : 'm_glare_ok'; } else { glare.ok = true; glare.msg = 'm_glare_na'; }
  } else {
    const b = Capture.brightness();
    light.ok = b != null && b >= 60 && b <= 225;
    light.msg = b == null || light.ok ? (b == null ? 'm_glare_na' : 'm_light_ok') : (b < 60 ? 'm_light_dark' : 'm_light_bright');
    face.ok = true; face.msg = 'm_glare_na'; glare.ok = true; glare.msg = 'm_glare_na';
  }
  render();
  const lvl = [];
  for (let i = 0; i < 8; i++) { lvl.push(Capture.micLevel()); await sleep(120); }
  if (tok !== c.token) return;
  lvl.sort((x, y) => x - y);
  sound.ok = lvl[Math.floor(lvl.length / 2)] < 0.03; sound.msg = sound.ok ? 'm_sound_ok' : 'm_sound_bad';
  try {
    const h = await API.health(); S.health = h;
    const mp = h.capabilities.mediapipe, lb = h.capabilities.librosa, problems = [];
    if (!mp.solutions_api) problems.push(mp.detail || 'MediaPipe');
    if (!lb.installed) problems.push('librosa');
    server.ok = problems.length === 0;
    server.msg = server.ok ? 'm_server_ok' : 'm_server_bad'; server.vars = { why: problems.join('; ') };
  } catch (e) { server.ok = false; server.msg = 'm_server_bad'; server.vars = { why: e.message }; }
  r.state = 'done'; r.pass = r.items.every((i) => i.ok);
  render();
}

/* camera loop for the gaze test */
async function frameLoop(kind) {
  const c = S.ci, run = c[kind], tok = c.token;
  const post = API.gazeFrame;
  let fails = 0;
  while (c.token === tok && run.phase === 'running') {
    const t0 = performance.now();
    try {
      const blob = await Capture.grabFrame();
      if (c.token !== tok || run.phase !== 'running') return;
      const r = await post(c.sid, blob, Capture.captureMs());
      if (c.token !== tok || run.phase !== 'running') return;
      fails = 0;
      run.st = r.state;
      if (r.result) { run.res = r.result; run.phase = 'done'; render(); return; }
      updateGaze();
    } catch (e) {
      if (c.token !== tok) return;
      fails++;
      if (fails >= 4 || (e.status && e.status !== 400 && e.status !== 422)) { run.phase = 'idle'; run.err = e.message; render(); return; }
      await sleep(300);
    }
    await sleep(Math.max(0, 66 - (performance.now() - t0)));
  }
}
/* speak a picture-quality hint once when it first appears (and again only after 20 s) */
function hintSpeak(run, st) {
  const issue = st && st.quality ? st.quality.issue : null;
  if (!issue) { run.hint = null; return; }
  const now = Date.now();
  if (run.hint !== issue || now - (run.hintAt || 0) > 20000) { run.hint = issue; run.hintAt = now; Say.say('q_' + issue); }
}
function updateGaze() {
  const g = S.ci.gaze, st = g.st, li = $('#liveInfo'), gs = $('#gazeStage');
  if (li) li.innerHTML = gazeLive();
  if (gs) gs.innerHTML = gazeStage();
  if (st && st.state === 'CALIBRATION') {
    if (st.calibration_failed) { if (g.spoken !== 'fail') { g.spoken = 'fail'; Say.say('gz_calfail'); } }
    else if (st.calibration_stage && g.spoken !== st.calibration_stage) { g.spoken = st.calibration_stage; Say.say({ LEFT: 'gz_left', CENTER: 'gz_mid', RIGHT: 'gz_right' }[st.calibration_stage]); }
  } else if (st && st.state !== 'CALIBRATION') hintSpeak(g, st);
}
function updateVoice() { const li = $('#liveInfo'); if (li) li.innerHTML = voiceLive(); }

async function testStart(kind) {
  const c = S.ci, run = c[kind], startFn = API.gazeStart;
  const tok = ++c.token;
  run.err = ''; run.res = null; run.st = null; run.spoken = null; run.hint = null;
  Say.stop();
  try {
    await ensureSession();
    const r = await startFn(c.sid);
    if (c.token !== tok) return;
    run.st = r.state; run.phase = 'running';
  } catch (e) { run.phase = 'idle'; run.err = e.message; render(); return; }
  render();
  frameLoop(kind);
}
async function testStop(kind) {
  const c = S.ci, run = c[kind], stopFn = API.gazeStop;
  c.token++;
  try { const r = await stopFn(c.sid); run.st = r.state; run.res = r.result; run.phase = 'done'; }
  catch (e) { run.phase = 'idle'; run.err = e.message; }
  render();
}

/* Blinks are measured quietly while the person does the voice task, so blinking is not a task of its own.
   The camera frames go to the same blink analyser as before. Starting at the countdown means the countdown
   and the first seconds of speaking are the warm-up that is not counted. Any failure here is ignored: the
   voice test must never depend on it, and no spoken hints are given (they would be recorded by the microphone). */
async function passiveBlink(tok) {
  const c = S.ci, pb = c.pblink;
  pb.on = false; pb.err = '';
  try { await API.blinkStart(c.sid, 'voice'); } catch (e) { pb.err = e.message; return; }
  if (c.token !== tok) return;
  pb.on = true;
  let fails = 0;
  while (pb.on && c.token === tok) {
    const t0 = performance.now();
    try {
      const blob = await Capture.grabFrame();
      if (!pb.on || c.token !== tok) break;
      const r = await API.blinkFrame(c.sid, blob, Capture.captureMs());
      fails = 0;
      if (r.state && r.state.done) { pb.on = false; break; }
    } catch (e) {
      if (++fails >= 5) { pb.err = e.message; pb.on = false; break; }
      await sleep(300);
    }
    await sleep(Math.max(0, 66 - (performance.now() - t0)));
  }
}
async function passiveBlinkStop() {
  const c = S.ci;
  if (!c.pblink.on) return;
  c.pblink.on = false;
  try { await API.blinkStop(c.sid); } catch (e) { /* the voice test goes on without it */ }
}

/* voice */
async function voiceRun() {
  const c = S.ci, v = c.voice, tok = ++c.token;
  v.err = ''; v.res = null; v.level = 0; v.t = 3; v.phase = 'count';
  try { await ensureSession(); } catch (e) { v.phase = 'error'; v.err = e.message; render(); return; }
  render();
  await Say.say('v_ready');                       // finish speaking BEFORE recording, so the prompt is not recorded
  if (c.token !== tok) return;
  passiveBlink(tok);                              // camera frames start with the countdown (not awaited)
  for (let i = 3; i > 0; i--) { v.t = i; updateVoice(); await sleep(1000); if (c.token !== tok) return; }
  const rec = new Capture.Recorder();
  try { await rec.start(); } catch (e) { c.pblink.on = false; v.phase = 'error'; v.err = e.message || 'Could not start recording.'; render(); return; }
  Say.stop();
  c.rec = rec; v.phase = 'rec'; v.t = 0; v.total = VOICE_SECONDS; render();
  const wall = performance.now();
  while (c.token === tok) {
    await sleep(200);
    if (c.token !== tok) return;
    v.t = Math.min(v.total, rec.seconds); v.level = Capture.micLevel(); updateVoice();
    if (rec.seconds >= v.total || performance.now() - wall > (v.total + 8) * 1000) break;
  }
  if (c.token !== tok) return;
  const wav = rec.stop(); c.rec = null;
  Say.say('v_thanks');
  v.phase = 'upload'; v.step = 'Uploading the recording…'; v.pct = 5; render();
  await passiveBlinkStop();
  try {
    await API.voiceSubmit(c.sid, wav, Lang.get());
    if (c.token !== tok) return;
    v.phase = 'proc';
    for (let n = 0; n < 400 && c.token === tok; n++) {
      await sleep(1000);
      const s = await API.voiceStatus(c.sid);
      if (c.token !== tok) return;
      if (s.status === 'done') { v.res = s.result; v.phase = 'done'; render(); return; }
      if (s.status === 'error') { v.phase = 'error'; v.err = s.error || 'The voice analysis failed.'; render(); return; }
      if (s.progress) { v.step = s.progress.step; v.pct = Math.max(5, s.progress.pct || 0); }
      updateVoice();
    }
    if (c.token === tok) { v.phase = 'error'; v.err = 'The analysis took too long. Please try again.'; render(); }
  } catch (e) { if (c.token === tok) { v.phase = 'error'; v.err = e.message; render(); } }
}

/* ---------------- language tasks ---------------- */
function updateSp() {
  const li = $('#liveInfo'), id = S.ci.sp.active;
  if (li) li.innerHTML = spLive();
  const b = $('#spStop');
  if (b && id) b.disabled = S.ci.sp.tasks[id].t < S.ci.sp.tasks[id].min;
}
async function spRun(id) {
  const c = S.ci, sp = c.sp;
  if (sp.active || spOff()) return;
  const tk = sp.tasks[id];
  Object.assign(tk, { err: '', res: null, level: 0, t: 0, stop: false, skipped: false, phase: 'count' });
  sp.active = id;
  const tok = ++c.token;
  render();
  try { await ensureSession(); await spLoadDefs(); } catch (e) { return spFail(id, e.message); }
  if (c.token !== tok) return;
  const def = spDef(id);
  tk.total = def.duration_s; tk.min = def.min_s;
  if (id === 'recall') {
    if (!def.story) return spFail(id, t('sp_nostory'));
    tk.phase = 'story'; render();
    Say.sayText(def.story);                         // read the story aloud while it is on screen
    return;                                         // the person presses "Hide the story" to continue
  }
  spCapture(id, tok);
}
function spFail(id, msg) {
  const sp = S.ci.sp;
  sp.tasks[id].phase = 'error'; sp.tasks[id].err = msg; sp.active = null; render();
}
async function spCapture(id, tok) {
  const c = S.ci, tk = c.sp.tasks[id];
  tk.phase = 'count'; tk.t = 3; render();
  await Say.say(id === 'recall' ? 'sp_retell' : 'sp_' + id + '_i');   // speak BEFORE recording so the prompt is not recorded
  if (c.token !== tok) return;
  for (let i = 3; i > 0; i--) { tk.t = i; updateSp(); await sleep(1000); if (c.token !== tok) return; }
  const rec = new Capture.Recorder();
  try { await rec.start(); } catch (e) { return spFail(id, e.message || 'Could not start recording.'); }
  Say.stop();
  c.rec = rec; tk.phase = 'rec'; tk.t = 0; tk.stop = false; render();
  const wall = performance.now();
  while (c.token === tok) {
    await sleep(200);
    if (c.token !== tok) return;
    tk.t = Math.min(tk.total, rec.seconds); tk.level = Capture.micLevel(); updateSp();
    if (rec.seconds >= tk.total || (tk.stop && rec.seconds >= tk.min) || performance.now() - wall > (tk.total + 8) * 1000) break;
  }
  if (c.token !== tok) return;
  const wav = rec.stop(); c.rec = null;
  Say.say('v_thanks');
  tk.phase = 'upload'; render();
  try {
    await API.speechSubmit(c.sid, id, wav, Lang.get());
    if (c.token !== tok) return;
    tk.phase = 'proc'; render();
    for (let n = 0; n < 240 && c.token === tok; n++) {
      await sleep(1500);
      const s = await API.speechStatus(c.sid, id);
      if (c.token !== tok) return;
      if (s.status === 'done') { tk.res = s.result; tk.phase = 'done'; c.sp.active = null; render(); return; }
      if (s.status === 'error' || s.status === 'unavailable') return spFail(id, s.error || 'The analysis failed.');
    }
    if (c.token === tok) spFail(id, 'The analysis took too long. Please try again.');
  } catch (e) { if (c.token === tok) spFail(id, e.message); }
}
function spCancel() {
  const c = S.ci, id = c.sp.active;
  c.token++;
  if (c.rec) { try { c.rec.cancel(); } catch (e) { /* ignore */ } c.rec = null; }
  Say.stop();
  if (id) { const tk = c.sp.tasks[id]; tk.phase = tk.res ? 'done' : 'idle'; }
  c.sp.active = null;
  render();
}

/* ---------------- dialogs ---------------- */
function profileModal() {
  const p = S.profile || {};
  modal(`<h2 id="dlgT">Who is being screened?</h2><p class="sub">Used on reports. Saved on this device only.</p>
  <label class="fld"><span>Name</span><input id="pf-name" maxlength="80" autocomplete="off" value="${esc(p.name || '')}" style="width:100%;padding:12px;border-radius:12px;border:1px solid var(--line);font:inherit"></label>
  <label class="fld"><span>Age (optional)</span><input id="pf-age" inputmode="numeric" maxlength="3" value="${esc(p.age || '')}" style="width:100%;padding:12px;border-radius:12px;border:1px solid var(--line);font:inherit"></label>
  <div id="pf-err"></div>
  <div class="dlg-actions"><button class="btn" data-act="close">Cancel</button><button class="btn primary" data-act="profile-save">Save</button></div>`);
}
function helpModal() {
  modal(`<h2 id="dlgT">How can we help?</h2><div class="stack" style="gap:8px">
  <button class="pcard" style="grid-template-columns:auto 1fr" data-act="tour">${ic('play')}<b>Take the quick tour</b></button>
  <button class="pcard" style="grid-template-columns:auto 1fr" data-act="go-close" data-arg="help">${ic('help')}<b>Open the Help page</b></button></div>
  <div class="callout crit">${ic('alert')}<div><b>Emergency?</b>Call 112 now for sudden confusion, severe headache or trouble speaking.</div></div>`);
}
function moreModal() {
  modal(`<h2 id="dlgT">More</h2><div class="stack" style="gap:8px">${[['reports', 'file', 'Reports'], ['help', 'help', 'Help'], ['settings', 'gear', 'Settings']].map((x) => `<button class="pcard" style="grid-template-columns:auto 1fr" data-act="go-close" data-arg="${x[0]}">${ic(x[1])}<b>${x[2]}</b></button>`).join('')}</div>`);
}

/* ---------------- reports ---------------- */
function download(name, text, type) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
function csvText(R) {
  const q = (v) => '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"';
  const rows = [['field', 'value'], ['name', S.profile ? S.profile.name : ''], ['age', S.profile ? S.profile.age || '' : ''], ['date', S.lastWhen],
    ['overall_score', R.overall.score], ['overall_level', R.overall.level], ['tests_used', R.overall.used.join('+')]];
  ['eye', 'gaze', 'voice'].forEach((k) => { rows.push([k + '_score', R[k].score], [k + '_level', R[k].level]); });
  const e = R.eye, g = R.gaze;
  rows.push(['blink_measured_during', e.context || ''], ['blink_rate_per_min', e.blink_rate], ['total_blinks', e.total_blinks], ['eye_openness_pct', e.openness_pct], ['micro_sleeps', e.micro_sleeps], ['partial_blinks', e.partial_blinks],
    ['gaze_accuracy_pct', g.accuracy], ['gaze_avg_reaction_s', g.avg_reaction_time], ['gaze_avg_saccade_px_s', g.avg_saccade_speed]);
  if (R.certainty) rows.push(['result_confidence', R.certainty.level], ['result_confidence_reasons', (R.certainty.reasons || []).map((r) => r.code).join(' ')]);
  if (S.trend && S.history[0] && S.trend.when === S.history[0].when) rows.push(['own_baseline_trend', S.trend.data.trend], ['own_baseline_matching_checkins', S.trend.data.n_matching]);
  const sp = R.speech;
  if (sp && sp.available) {
    rows.push(['speech_in_overall_score', 'no'], ['speech_checks_outside_limits', sp.signals.fired], ['speech_checks_applicable', sp.signals.applicable]);
    Object.keys(sp.tasks).forEach((id) => {
      const r = sp.tasks[id];
      if (r.status !== 'done') return;
      rows.push([id + '_reliable', r.reliable ? 'yes' : 'no'], [id + '_language', r.language]);
      Object.keys(r.features || {}).forEach((k) => rows.push([id + '_' + k, r.features[k]]));
    });
  }
  return rows.map((r) => r.map(q).join(',')).join('\n');
}

/* ---------------- tour ---------------- */
const TOUR = [
  { v: 'home', s: '.hero .checkin', t: 'Start here', d: 'A check-in has a few short tasks: eyes, voice and language.' },
  { v: 'home', s: 'nav:checkin', t: 'Check-in', d: 'Run the tests from here at any time.' },
  { v: 'checkin', s: '.flowbar', t: 'Steps', d: 'Each step is one test. You can skip any of them.' },
  { v: 'checkin', s: '.flownav', t: 'Next and Back', d: 'Move between steps here. Next unlocks when a step is done.' },
  { v: 'results', s: '.tabs', t: 'Results', d: 'Overview, test details and how the score is made.' },
  { v: 'history', s: 'nav:history', t: 'History', d: 'Past check-ins and the trend over time.' },
  { v: 'reports', s: '[data-act="print"]', t: 'Report', d: 'Print or save a summary to share with a doctor.' },
  { v: 'settings', s: '.setrow', t: 'Settings', d: 'Profile, text size and data on this device.' },
];
const vis = (e) => e && e.getClientRects().length > 0;
function tourFind(s) { const q = s.startsWith('nav:') ? `#nav [data-arg="${s.slice(4)}"],#tabbar [data-arg="${s.slice(4)}"]` : s; return [...document.querySelectorAll(q)].find(vis); }
function tourShow() {
  const st = TOUR[S.tourI]; S.tourOn = true;
  if (S.view !== st.v) go(st.v); else render();
  if (!$('#tour')) { const t = document.createElement('div'); t.id = 'tour'; t.innerHTML = '<div class="tr-back"></div><div class="tr-spot"></div><div class="tr-pop" role="dialog" aria-live="polite"></div>'; document.body.appendChild(t); }
  requestAnimationFrame(() => requestAnimationFrame(tourPlace));
}
function tourPlace() {
  const root = $('#tour'); if (!root) return;
  const st = TOUR[S.tourI], el = tourFind(st.s);
  if (!el) { S.tourI < TOUR.length - 1 ? (S.tourI++, tourShow()) : tourEnd(true); return; }
  el.scrollIntoView({ block: 'center' });
  const r = el.getBoundingClientRect(), pad = 6, vw = innerWidth, vh = innerHeight;
  Object.assign(root.querySelector('.tr-spot').style, { left: r.left - pad + 'px', top: r.top - pad + 'px', width: r.width + pad * 2 + 'px', height: r.height + pad * 2 + 'px' });
  const pop = root.querySelector('.tr-pop'), lastStep = S.tourI === TOUR.length - 1;
  pop.innerHTML = `<i class="tr-arrow"></i><span class="tr-n">${S.tourI + 1} of ${TOUR.length}</span><b>${st.t}</b><p>${st.d}</p><div class="tr-act"><button class="link" data-act="tour-end">Skip</button><span class="sp"></span>${S.tourI ? '<button class="btn sm" data-act="tour-back">Back</button>' : ''}<button class="btn sm primary" data-act="tour-next">${lastStep ? 'Done' : 'Next'}</button></div>`;
  const w = Math.min(300, vw - 24); pop.style.width = w + 'px';
  const h = pop.offsetHeight, ar = pop.querySelector('.tr-arrow');
  let top, side; const below = vh - (r.bottom + pad) - 14, above = r.top - pad - 14;
  if (below >= h) { top = r.bottom + pad + 12; side = 'up'; } else if (above >= h) { top = r.top - pad - 12 - h; side = 'down'; } else { top = Math.max(12, vh - h - 84); side = 'none'; }
  const left = Math.min(Math.max(12, r.left + r.width / 2 - w / 2), vw - w - 12);
  pop.style.left = left + 'px'; pop.style.top = top + 'px';
  ar.className = 'tr-arrow ' + side; ar.style.left = Math.min(Math.max(18, r.left + r.width / 2 - left), w - 18) + 'px';
  const nb = pop.querySelector('.btn.primary'); if (nb) nb.focus({ preventScroll: true });
}
function tourEnd(done) { const t = $('#tour'); if (t) t.remove(); S.tourOn = false; if (S.view !== 'home') go('home'); toast(done ? 'That is the tour. Enjoy.' : 'Tour closed'); store.set('toured', true); }

/* ---------------- actions ---------------- */
const ACT = {
  go: (a, el) => { if (el && el.dataset.tab) S.rtab = el.dataset.tab; closeModal(); go(a); },
  'go-close': (a) => { closeModal(); go(a); },
  close: () => closeModal(),
  more: () => moreModal(),
  'help-modal': () => helpModal(),
  profile: () => profileModal(),
  'profile-save': () => {
    const name = $('#pf-name').value.trim().replace(/\s+/g, ' '), age = $('#pf-age').value.trim();
    const fail = (m) => { $('#pf-err').innerHTML = errBox(m); };
    if (!name) return fail('Please enter a name.');
    if (age && (!/^\d{2,3}$/.test(age) || +age < 18 || +age > 120)) return fail('Age must be a number between 18 and 120, or left empty.');
    S.profile = { name, age: age || '' }; store.set('profile', S.profile);
    closeModal(); render(); toast('Profile saved');
    const cb = S.afterProfile; S.afterProfile = null; if (cb) cb();
  },
  tour: () => { closeModal(); S.tourI = 0; tourShow(); },
  'tour-next': () => { S.tourI++; if (S.tourI >= TOUR.length) { tourEnd(true); return; } tourShow(); },
  'tour-back': () => { S.tourI = Math.max(0, S.tourI - 1); tourShow(); },
  'tour-end': () => tourEnd(false),

  'ci-next': () => {
    const c = S.ci;
    if (c.step === 0 && !S.profile) { S.afterProfile = () => ciGo(1); profileModal(); return; }
    ciGo(c.step + 1);
  },
  'ci-back': () => ciGo(S.ci.step - 1),
  'ci-skip': (k) => { S.ci[k].skipped = true; ciGo(S.ci.step + 1); },
  'ci-leave': () => { if (confirm(t('leave_confirm'))) go('home'); },
  lang: (a) => { Lang.set(a); Say.stop(); render(); if (S.view === 'checkin') spLoadDefs().then(() => { if (S.view === 'checkin' && CI_STEPS[S.ci.step][0] === 'speech') render(); }); },
  'audio-toggle': () => { Say.setEnabled(!Say.enabled()); render(); },
  'say-again': () => stepSay(),
  'voice-test': () => { Say.setEnabled(true); Say.say('room_intro'); toast(t('hear')); },
  glasses: (a) => { S.ci.glasses = a === '1'; store.set('glasses', S.ci.glasses); render(); },
  'ci-results': () => { S.rtab = 'overview'; go('results'); },
  'ci-finish': () => ciFinish(),
  'room-run': () => roomRun(),
  'room-force': () => { S.ci.room.pass = true; render(); },
  consent: () => { S.ci.consent = !S.ci.consent; render(); },
  'gaze-run': () => testStart('gaze'),
  'gaze-stop': () => testStop('gaze'),
  'voice-run': () => voiceRun(),
  'voice-cancel': () => { const c = S.ci; c.token++; c.pblink.on = false; if (c.rec) { try { c.rec.cancel(); } catch (e) { /* ignore */ } c.rec = null; } c.voice.phase = 'idle'; render(); },

  'sp-run': (id) => spRun(id),
  'sp-hide': () => { const c = S.ci, id = c.sp.active; if (!id || c.sp.tasks[id].phase !== 'story') return; Say.stop(); spCapture(id, ++c.token); },
  'sp-stop': () => { const c = S.ci, id = c.sp.active; if (id && c.sp.tasks[id].t >= c.sp.tasks[id].min) c.sp.tasks[id].stop = true; },
  'sp-cancel': () => spCancel(),
  'sp-skip': (id) => { S.ci.sp.tasks[id].skipped = true; render(); },
  'sp-skip-all': () => { SP_IDS.forEach((id) => { const tk = S.ci.sp.tasks[id]; if (tk.phase !== 'done') tk.skipped = true; }); ciGo(S.ci.step + 1); },

  rtab: (a) => { S.rtab = a; render(); },
  copy: () => {
    const R = latestResults(), txt = reportText(R, S.profile, S.lastWhen);
    const done = () => toast('Summary copied');
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(done, () => toast('Could not copy'));
    else { const t = document.createElement('textarea'); t.value = txt; document.body.appendChild(t); t.select(); try { document.execCommand('copy'); done(); } catch (e) { toast('Could not copy'); } t.remove(); }
  },
  csv: () => download('screening-summary.csv', csvText(latestResults()), 'text/csv'),
  print: () => window.print(),
  'clear-history': () => { if (!confirm('Delete all saved check-ins and the last result from this device?')) return; S.history = []; S.lastResults = null; S.results = null; S.lastWhen = ''; store.del('history'); store.del('last'); render(); toast('History cleared'); },
  size: (a) => { document.documentElement.classList.toggle('large', a === 'l'); store.set('size', a); render(); },
  switch: (k) => { S.settings[k] = !S.settings[k]; store.set('settings', S.settings); render(); },
  'refresh-health': () => API.health().then((h) => { S.health = h; render(); }).catch(() => { S.health = null; render(); toast('Could not reach the server'); }),
};

document.addEventListener('click', (e) => {
  if (e.target.id === 'ov') { closeModal(); return; }
  const b = e.target.closest('[data-act]');
  if (!b || b.disabled) return;
  const fn = ACT[b.dataset.act];
  if (fn) { e.preventDefault(); fn(b.dataset.arg, b); }
});
document.addEventListener('keydown', (e) => {
  if (S.tourOn) {
    if (e.key === 'Escape') tourEnd(false); else if (e.key === 'ArrowRight') ACT['tour-next'](); else if (e.key === 'ArrowLeft') ACT['tour-back']();
    return;
  }
  if (e.key === 'Escape' && !$('#ov').hidden) { closeModal(); return; }
  if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('[role="button"][data-act]')) { e.preventDefault(); e.target.click(); }
});
window.addEventListener('hashchange', () => { const v = location.hash.replace('#/', ''); if (v && v !== S.view) go(v); });
let rz; window.addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => { if (S.tourOn) tourPlace(); }, 120); });
window.addEventListener('beforeunload', () => { if (S.ci.sid) { try { navigator.sendBeacon && 0; } catch (e) { /* ignore */ } } Capture.stop(); });

/* ---------------- start ---------------- */
(function init() {
  const v = location.hash.replace('#/', '');
  S.view = VIEWS[v] ? v : 'home';
  render();
  API.health().then((h) => { S.health = h; if (S.view === 'settings') render(); }).catch(() => {});
  loadTrend();
})();
