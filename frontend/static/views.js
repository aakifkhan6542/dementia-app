/* Pure rendering: every function returns an HTML string from the current state S (defined in app.js). */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const ic = (n, x = '') => `<svg class="ic" ${x} aria-hidden="true"><use href="#i-${n}"/></svg>`;
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const chip = (cls, txt) => `<span class="chip ${cls}">${txt}</span>`;
const fmt = (v, d = 0) => (v == null || Number.isNaN(Number(v)) ? '—' : Number(v).toFixed(d));
const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

/* ---- bands (thresholds are the ones in core/scoring.py: risk_level) ---- */
const BANDS = ['LOW', 'MILD', 'MODERATE', 'HIGH', 'VERY HIGH'];
const BAND_RANGE = { LOW: '0–19', MILD: '20–39', MODERATE: '40–59', HIGH: '60–79', 'VERY HIGH': '80–100' };
const LV = {
  LOW: { cls: 't-ok', color: '#7CCBAB', tip: 'No strong signs in today’s tests. Repeat if you notice changes, for example in 6 to 12 months.' },
  MILD: { cls: 't-sky', color: '#9CC7E8', tip: 'A few signals are slightly outside the usual range. Repeat in a few months and mention any changes to a doctor.' },
  MODERATE: { cls: 't-warn', color: '#EBD27A', tip: 'Some signals are outside the usual range. Consider talking to a doctor about memory and thinking.' },
  HIGH: { cls: 't-peach', color: '#EBB27A', tip: 'Several signals are outside the usual range. We recommend seeing a doctor soon.' },
  'VERY HIGH': { cls: 't-crit', color: '#E79AA9', tip: 'Many signals are outside the usual range. Please see a doctor soon for a proper assessment.' },
};
const lv = (level) => LV[level] || { cls: 't-mute', color: '#C9D8D3', tip: '' };
/** One line about the sound quality of the voice recording (shown only when it was not good). */
const audioLine = (q) => (q && q.grade && q.grade !== 'good' && (q.messages || []).length
  ? `<div class="callout ${q.grade === 'poor' ? 'warn' : 'info'}" style="margin-top:12px">${ic('alert')}<div><b>Recording quality: ${q.grade === 'poor' ? 'poor' : 'only fair'}</b>${q.messages.map((m) => esc(m)).join(' ')}</div></div>` : '');
const TESTS = { eye: ['Blink analysis', 'eye'], gaze: ['Gaze test', 'game'], voice: ['Voice test', 'mic'] };

/* ---- page chrome ---- */
const NAV = [['home', 'Home', 'home'], ['checkin', 'Check-in', 'check'], ['results', 'Results', 'chart'], ['history', 'History', 'clock'], ['reports', 'Reports', 'file'], ['-'], ['help', 'Help', 'help'], ['settings', 'Settings', 'gear']];
const initials = (n) => (n || '').split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('') || '?';

function renderShell() {
  $('#nav').innerHTML = NAV.map((n) => (n[0] === '-' ? '<div class="sep"></div>' : `<button data-act="go" data-arg="${n[0]}" ${S.view === n[0] ? 'aria-current="page"' : ''}>${ic(n[2])}<span>${n[1]}</span></button>`)).join('');
  const tb = [['home', 'Home', 'home'], ['checkin', 'Check-in', 'check'], ['results', 'Results', 'chart'], ['history', 'History', 'clock']];
  $('#tabbar').innerHTML = tb.map(([v, l, i]) => `<button data-act="go" data-arg="${v}" ${S.view === v ? 'aria-current="page"' : ''}>${ic(i)}<span>${l}</span></button>`).join('') +
    `<button data-act="more" ${['reports', 'help', 'settings'].includes(S.view) ? 'aria-current="page"' : ''}>${ic('more')}<span>More</span></button>`;
  const p = S.profile;
  $('#whoBtn').innerHTML = p ? `<span class="av a1">${esc(initials(p.name))}</span><span class="nm">${esc(p.name)}</span>` : `<span class="av a1">+</span><span class="nm">Set up profile</span>`;
  $('#whoBtn').setAttribute('data-act', 'profile');
  $('#whoBtn').setAttribute('role', 'button');
  $('#whoBtn').setAttribute('tabindex', '0');
  $('#acct').innerHTML = p ? `<span class="av a2">${esc(initials(p.name))}</span><span><b>${esc(p.name)}</b><small>Screened person</small></span>` : '';
}
const head = (title, sub, right = '') => `<div class="pagehead"><div><h1>${title}</h1>${sub ? `<p>${sub}</p>` : ''}</div>${right}</div>`;
const empty = (title, txt, btn, act, arg) => `<div class="card"><div class="empty"><div class="ill">${ic('check')}</div><h2 class="t">${title}</h2><p class="sub">${txt}</p><button class="btn primary big" data-act="${act}" data-arg="${arg || ''}">${btn}</button></div></div>`;
const errBox = (msg) => `<div class="err" role="alert">${ic('alert')}<div>${esc(msg)}</div></div>`;

/* ---- small building blocks ---- */
function ring(score, level, label = 'of 100') {
  const c = lv(level).color;
  return `<div class="ring" style="--v:${Math.max(0, Math.min(100, score || 0))};--c:${c}" role="img" aria-label="Score ${fmt(score)} out of 100, ${esc(level)}"><div><b>${fmt(score)}</b><small>${label}</small></div></div>`;
}
function bandScale(level) {
  return `<div class="bands" aria-hidden="true">${BANDS.map((b) => `<span class="${b === level ? 'on' : ''}" style="${b === level ? 'background:' + lv(b).color : ''}">${b === 'VERY HIGH' ? 'Very high' : b[0] + b.slice(1).toLowerCase()}<br>${BAND_RANGE[b]}</span>`).join('')}</div>`;
}
function bars(items, max) {
  const m = max || Math.max(1, ...items.map((i) => i.value));
  return `<div class="stack" style="gap:10px">${items.map((i) => `<div class="cb"><span>${esc(i.label)}</span><span class="tr"><i style="width:${Math.max(0, Math.min(100, (i.value / m) * 100))}%"></i></span><span class="v">${esc(i.text)}</span></div>`).join('')}</div>`;
}
const QTXT = { glare: 'Glare on glasses', dark: 'Picture too dark', bright: 'Picture too bright', blurry: 'Blurry picture', no_face: 'Face often out of view', low_fps: 'Low camera frame rate', too_few_frames: 'Too few frames', no_frames: 'No frames received' };
function qLine(q) {
  if (!q) return '';
  const cls = { good: 't-ok', fair: 't-warn', poor: 't-crit' }[q.grade] || 't-mute';
  return `<p class="small" style="margin-top:10px">${chip(cls, 'Picture quality: ' + esc(q.grade))} <span class="muted">${(q.issues || []).map((i) => esc(QTXT[i] || i)).join(', ')}${q.fps ? (q.issues && q.issues.length ? ' · ' : '') + fmt(q.fps, 0) + ' frames/s' : ''}</span></p>`;
}
const excludedNote = (name) => `<div class="callout warn" style="margin-top:12px">${ic('alert')}<div><b>Not counted in the overall score</b>The camera picture for the ${name} was poor, so the result would not be reliable. Fix the light or glare and repeat it.</div></div>`;
const mini = (rows) => `<div class="mini">${rows.map(([l, v]) => `<div><small>${l}</small><b>${v}</b></div>`).join('')}</div>`;

/* ---- stored data helpers ---- */
const latestResults = () => S.results || S.lastResults || null;

/* ---- confidence in one result, and comparison with the person's own earlier check-ins ---- */
const isUnclear = (R) => !!(R && R.certainty && R.certainty.unclear);
const isLimited = (R) => !!(R && R.certainty && R.certainty.level === 'limited');
const bandChip = (R) => (isUnclear(R) ? chip('t-warn', 'Unclear') : chip(lv(R.overall.level).cls, esc(R.overall.level)));
function certaintyCard(R) {
  const c = R.certainty;
  if (!c || !c.reasons || !c.reasons.length) return '';
  const un = c.unclear;
  return `<div class="callout ${un ? 'warn' : 'info'}" style="margin-bottom:14px">${ic(un ? 'alert' : 'info')}<div><b>${un ? 'This result is unclear. Please repeat the check-in.' : 'This result has limits.'}</b>
    <ul class="next" style="margin-top:6px">${c.reasons.map((r) => `<li>${ic('flag')}<span>${esc(r.text)}</span></li>`).join('')}</ul>
    ${un ? '<p class="small" style="margin-top:6px">Repeat in good light, with no glare on glasses, at a calm time of day. The score is still shown, but do not rely on the band.</p>' : ''}</div></div>`;
}
const TREND_CHIP = { building: ['t-mute', 'Building baseline'], stable: ['t-ok', 'Close to your usual'], watch: ['t-warn', 'Worth repeating'], unclear: ['t-mute', 'Not compared'] };
const SKIP_TEXT = { other_person: 'another person', glasses_differ: 'different glasses setting', language_differs: 'different language', blink_context_differs: 'blinks measured differently', unclear: 'unclear result' };
function trendCard() {
  const T = S.trend, h = S.history[0];
  if (!T || !h || T.when !== h.when) return '';
  const d = T.data, tc = TREND_CHIP[d.trend] || TREND_CHIP.building;
  const skipped = Object.keys(d.skipped || {}).map((k) => `${d.skipped[k]} ${SKIP_TEXT[k] || k}`).join(', ');
  const chg = (m) => (m.change === 'same' ? chip('t-ok', 'Same') : chip(m.worse === true ? 't-warn' : m.worse === false ? 't-ok' : 't-lav', (m.change === 'higher' ? 'Higher' : 'Lower') + (m.worse === true ? ' · worse way' : m.worse === false ? ' · better way' : '')));
  const sign = (v) => (v > 0 ? '+' : '') + fmt(v, 1);
  const table = d.metrics.length ? `<div class="tbl-wrap"><table class="tbl" style="margin-top:12px"><tr><th align="left">Measure</th><th align="left">Now</th><th align="left">Your baseline</th><th align="left">Since last time</th><th align="left"></th></tr>${d.metrics.map((m) => `<tr><td>${esc(m.label)}</td><td>${fmt(m.current, 1)}</td><td>${fmt(m.baseline, 1)}</td><td>${sign(m.since_last)}</td><td>${chg(m)}</td></tr>`).join('')}</table></div>` : '';
  return `<section class="card" style="margin-top:14px"><div class="row">${ic('chart')}<h2 style="font-size:1.1rem">Compared with your own earlier check-ins</h2><span class="sp"></span>${chip(tc[0], tc[1])}</div>
    <p style="margin-top:8px">${esc(d.headline)}</p>${table}
    <p class="small muted" style="margin-top:10px">${d.trend === 'unclear' ? esc(d.caveat) : `Compared with ${fmt(d.n_matching)} earlier check-in${d.n_matching === 1 ? '' : 's'} made the same way (same glasses setting, language and place where blinks were measured, and not unclear).${skipped ? ' Left out: ' + esc(skipped) + '.' : ''} The baseline is the middle value of your first check-ins, so slow change is not hidden. ${esc(d.caveat)}`}</p></section>`;
}

/* ================= HOME ================= */
function viewHome() {
  const p = S.profile, R = latestResults();
  const greet = p ? `Hello, ${esc(p.name.split(' ')[0])}` : 'Welcome';
  let result;
  if (R && R.overall && R.overall.available) {
    const o = R.overall, L = lv(o.level);
    result = `<section class="card result"><div class="row" style="gap:20px;flex-wrap:nowrap;align-items:center">${ring(o.score, isUnclear(R) ? 'N/A' : o.level)}<div style="display:grid;gap:8px"><p class="eyebrow">Latest result · ${esc(S.lastWhen || 'this session')}</p><h2 class="t" style="font-size:1.5rem">${bandChip(R)} Screening score</h2><p>${esc(isUnclear(R) ? 'Not clear enough to rely on. Please repeat the check-in.' : L.tip)}</p></div></div>
      <div class="row">${o.used.map((u) => chip('t-lav', TESTS[u][0])).join('')}</div>
      <div class="row"><button class="btn primary" data-act="go" data-arg="results">See full result${ic('arrow')}</button><button class="btn" data-act="go" data-arg="reports">${ic('file')}Report</button></div></section>`;
  } else {
    result = `<section class="card result"><p class="eyebrow">Latest result</p><h2 class="t" style="font-size:1.5rem">No result yet</h2><p class="sub">Do the first check-in to see a screening score here. It takes about 10 minutes.</p></section>`;
  }
  const start = `<section class="card checkin"><p class="eyebrow">Check-in</p><h2>${R ? 'Do another check-in' : 'Start the first check-in'}</h2>
    <ul class="tasks" style="margin-top:12px">${[['game', 'Eye task', 'Follow a dot with your eyes.'], ['mic', 'Voice task', 'Describe a picture for about 1 minute.'], ['file', 'Language tasks', 'Describe a picture, name animals, retell a story.']].map((t) => `<li>${ic(t[0])}<span><b>${t[1]}</b><br><span class="muted small">${t[2]}</span></span></li>`).join('')}</ul>
    <button class="btn primary big" style="margin-top:14px" data-act="go" data-arg="checkin">${ic('play')}Start</button></section>`;
  const stats = R && R.overall && R.overall.available ? ['eye', 'gaze', 'voice'].map((k) => {
    const t = R[k];
    return `<button class="stat" data-act="go" data-arg="results" data-tab="details"><span class="eyebrow">${TESTS[k][0]}</span><span class="num" style="font-size:1.8rem;font-weight:700">${t.available ? fmt(t.score) + '%' : 'Not done'}</span><span>${t.available ? chip(lv(t.level).cls, esc(t.level)) : chip('t-mute', 'Skipped')}</span></button>`;
  }).join('') : '';
  return head(greet, 'Early screening for memory and thinking changes, from eye movement, voice and language.') +
    (S.profile ? '' : `<div class="callout info">${ic('info')}<div><b>Set up a profile first</b>Add the name and age of the person being screened. It appears on reports.</div><button class="btn sm primary" data-act="profile" style="margin-left:auto">Set up</button></div>`) +
    `<div class="hero">${result}${start}</div>${stats ? `<div class="statrow">${stats}</div>` : ''}
    <div class="callout lav">${ic('shield')}<div><b>A screening, not a diagnosis</b>This app looks for signals that are worth a doctor’s attention. Only a doctor can diagnose a condition.</div></div>`;
}

/* ================= CHECK-IN ================= */
const CI_STEPS = [['start', 's_welcome'], ['room', 's_setup'], ['gaze', 's_eyes'], ['voice', 's_voice'], ['speech', 's_lang'], ['done', 's_finish']];
const SCENE = `<svg class="scene" viewBox="0 0 520 300" role="img" aria-label="A village scene: a house with a tree, a woman drawing water from a well, a boy flying a kite and a dog"><rect width="520" height="300" fill="#DCEAFB"/><circle cx="450" cy="55" r="30" fill="#FFF3C6"/><path d="M0 220 Q130 190 260 215 T520 205V300H0z" fill="#DCF3DA"/><rect x="60" y="130" width="130" height="95" fill="#FFE9DC"/><path d="M45 135 L125 80 L205 135z" fill="#FCE3EA"/><rect x="108" y="170" width="34" height="55" fill="#D9F0F0"/><rect x="70" y="150" width="26" height="24" fill="#DCEAFB"/><rect x="154" y="150" width="26" height="24" fill="#DCEAFB"/><rect x="232" y="150" width="14" height="75" fill="#C9A98A"/><circle cx="239" cy="130" r="42" fill="#A8DDC4"/><circle cx="270" cy="148" r="26" fill="#BDE7D3"/><rect x="330" y="185" width="46" height="30" rx="4" fill="#BFE3F5"/><rect x="336" y="160" width="34" height="8" fill="#8CC4DC"/><circle cx="420" cy="205" r="11" fill="#F6C9A8"/><rect x="410" y="214" width="20" height="34" rx="8" fill="#F5A3C4"/><circle cx="470" cy="150" r="11" fill="#F6C9A8"/><rect x="462" y="160" width="16" height="30" rx="6" fill="#9FD3F5"/><path d="M478 132 L500 78 L522 132 L500 124z" fill="#F7D77A"/><path d="M478 150 Q490 170 500 190" stroke="#8CC4DC" stroke-width="2" fill="none"/><ellipse cx="300" cy="240" rx="22" ry="11" fill="#E8C9A0"/><circle cx="318" cy="232" r="8" fill="#E8C9A0"/></svg>`;

const SCENE_B = `<svg class="scene" viewBox="0 0 520 300" role="img" aria-label="A kitchen: a woman talking on the phone, milk boiling over on the stove, a boy on a tilting stool reaching for a jar on a shelf, a cat, a window, a clock and a table"><rect width="520" height="300" fill="#FFF1E0"/><rect y="232" width="520" height="68" fill="#F3E3CF"/><rect x="36" y="28" width="104" height="94" rx="4" fill="#C9A98A"/><rect x="42" y="34" width="92" height="82" fill="#DCEAFB"/><circle cx="112" cy="58" r="12" fill="#FFF3C6"/><path d="M42 34h46v82H42z" fill="#FCE3EA" opacity=".85"/><line x1="88" y1="34" x2="88" y2="116" stroke="#C9A98A" stroke-width="3"/><line x1="42" y1="75" x2="134" y2="75" stroke="#C9A98A" stroke-width="3"/><circle cx="262" cy="52" r="24" fill="#fff" stroke="#C9A98A" stroke-width="4"/><line x1="262" y1="52" x2="262" y2="36" stroke="#5F7776" stroke-width="3" stroke-linecap="round"/><line x1="262" y1="52" x2="274" y2="58" stroke="#5F7776" stroke-width="3" stroke-linecap="round"/><rect x="332" y="86" width="150" height="8" rx="2" fill="#C9A98A"/><rect x="346" y="58" width="24" height="28" rx="5" fill="#D9F0F0"/><rect x="382" y="62" width="22" height="24" rx="5" fill="#FFE9DC"/><rect x="452" y="58" width="24" height="28" rx="5" fill="#DCF3DA"/><rect x="204" y="176" width="112" height="64" rx="5" fill="#E3E8EE"/><circle cx="232" cy="188" r="8" fill="#C5CEDA"/><circle cx="288" cy="188" r="8" fill="#C5CEDA"/><rect x="228" y="140" width="64" height="36" rx="5" fill="#BFC9D6"/><ellipse cx="260" cy="140" rx="38" ry="11" fill="#fff"/><path d="M224 142q-8 12-3 30q4 6 8-2q-1-16 0-28z M296 142q9 14 4 32q-5 5-8-3q2-16-1-27z" fill="#fff"/><circle cx="252" cy="124" r="5" fill="#fff" opacity=".8"/><circle cx="270" cy="120" r="4" fill="#fff" opacity=".8"/><circle cx="148" cy="148" r="13" fill="#F6C9A8"/><path d="M135 146q13-18 26 0z" fill="#8C6F5A"/><rect x="134" y="161" width="28" height="64" rx="11" fill="#F5A3C4"/><rect x="140" y="222" width="8" height="14" fill="#F6C9A8"/><rect x="150" y="222" width="8" height="14" fill="#F6C9A8"/><path d="M160 170q14-4 12-24" stroke="#F6C9A8" stroke-width="6" stroke-linecap="round" fill="none"/><rect x="166" y="130" width="9" height="18" rx="3" fill="#8CA0B3"/><g transform="rotate(-9 405 232)"><rect x="384" y="206" width="44" height="9" rx="2" fill="#C9A98A"/><line x1="388" y1="215" x2="382" y2="236" stroke="#C9A98A" stroke-width="5"/><line x1="424" y1="215" x2="430" y2="236" stroke="#C9A98A" stroke-width="5"/></g><circle cx="410" cy="150" r="12" fill="#F6C9A8"/><path d="M398 148q12-16 24 0z" fill="#5F4B3C"/><rect x="399" y="162" width="20" height="44" rx="8" fill="#9FD3F5"/><path d="M416 168L448 98" stroke="#F6C9A8" stroke-width="6" stroke-linecap="round"/><ellipse cx="466" cy="252" rx="19" ry="10" fill="#E8C9A0"/><circle cx="486" cy="245" r="8" fill="#E8C9A0"/><path d="M484 239l2-8 5 6zM491 241l5-6 1 8z" fill="#E8C9A0"/><path d="M448 252q-16 2-20-10" stroke="#E8C9A0" stroke-width="5" fill="none" stroke-linecap="round"/><rect x="18" y="196" width="94" height="9" rx="2" fill="#C9A98A"/><rect x="26" y="205" width="6" height="36" fill="#C9A98A"/><rect x="98" y="205" width="6" height="36" fill="#C9A98A"/><ellipse cx="52" cy="190" rx="9" ry="6" fill="#FCE3EA"/><ellipse cx="82" cy="190" rx="9" ry="6" fill="#D9F0F0"/></svg>`;

const camBox = (ovlId, ovl, w) => `<div class="cam" ${w ? `style="max-width:${w}px"` : ''}><video data-live muted playsinline autoplay></video>${ovlId ? `<div class="ovl" id="${ovlId}">${esc(ovl)}</div>` : ''}</div>`;

function ciCanNext() {
  const c = S.ci, k = CI_STEPS[c.step][0];
  return ({
    start: !!c.consent,
    room: c.room.pass,
    gaze: c.gaze.phase === 'done' || c.gaze.skipped,
    voice: c.voice.phase === 'done' || c.voice.skipped,
    speech: !c.sp.active && SP_IDS.every((id) => c.sp.tasks[id].phase === 'done' || c.sp.tasks[id].skipped),
    done: true,
  })[k];
}
const skipLink = (k) => `<button class="link" data-act="ci-skip" data-arg="${k}">${esc(t('skip'))}</button>`;
const qHint = (issue) => (issue ? `<div class="livechips">${chip('t-warn', ic('alert') + esc(t('q_' + issue)))}</div>` : '');
const gateOn = () => !(S.health && S.health.quality_gate === false);
function qBlock(q) {
  if (!q) return '';
  const cls = { good: 't-ok', fair: 't-warn', poor: 't-crit' }[q.grade] || 't-mute';
  const note = q.grade === 'poor' ? (gateOn() ? t('q_poor_note') : '') : q.grade === 'fair' ? t('q_fair_note') : '';
  return `<div class="livechips">${chip(cls, esc(t('q_' + q.grade)))}</div>${note ? `<div class="callout ${q.grade === 'poor' ? 'crit' : 'warn'}">${ic('alert')}<div>${esc(note)}</div></div>` : ''}`;
}

function roomItems(items) {
  return `<ul class="proc">${items.map((x) => `<li class="${x.ok ? 'on' : ''}">${ic(x.icon)}<span style="flex:1"><b>${esc(t(x.title))}</b><br><span class="small">${esc(t(x.msg, x.vars))}</span></span>${x.ok == null ? chip('t-mute', esc(t('st_check'))) : chip(x.ok ? 't-ok' : 't-warn', esc(t(x.ok ? 'st_good' : 'st_fix')))}</li>`).join('')}</ul>`;
}

function ciTools() {
  const lang = Lang.get();
  return `<div class="row ci-tools" style="justify-content:space-between;gap:10px;margin-bottom:6px">
    <div class="seg" role="group" aria-label="${esc(t('lang_label'))}"><button data-act="lang" data-arg="en" aria-pressed="${lang === 'en'}">English</button><button data-act="lang" data-arg="ml" aria-pressed="${lang === 'ml'}">മലയാളം</button></div>
    <div class="row" style="gap:8px"><button class="btn sm" data-act="say-again">${ic('mic')}${esc(t('hear'))}</button><button class="btn sm" data-act="audio-toggle" aria-pressed="${Say.enabled()}">${esc(t(Say.enabled() ? 'audio_on' : 'audio_off'))}</button></div></div>
    ${Say.mlMissing() && Say.enabled() ? `<div class="callout warn">${ic('info')}<div>${esc(t('no_ml_voice'))}</div></div>` : ''}`;
}

/* ---- language (speech content) step ---- */
const SP_IDS = ['picture_b', 'fluency', 'recall'];
const SP_ICON = { picture_b: 'eye', fluency: 'users', recall: 'file' };
const SP_RUNNING = ['story', 'count', 'rec', 'upload', 'proc'];
const spAsr = () => (S.health && S.health.capabilities && S.health.capabilities.asr) || null;
const spOff = () => { const a = spAsr(); return !!a && !(a.enabled && a.installed); };

function spSummary(id, tk) {
  const r = tk.res;
  if (!r) return '';
  if (!r.reliable) return `<div class="callout warn">${ic('alert')}<div><b>${esc(t('sp_little_t'))}</b>${esc(t('sp_little_d'))}</div></div>`;
  if (id === 'fluency') return chip('t-ok', esc(t('sp_animals', { n: r.features.animals_unique })));
  return chip('t-ok', esc(t('sp_units', { n: r.units.named.length, m: r.units.total })));
}
function spList() {
  const sp = S.ci.sp;
  return `<ul class="tasks sp-list">${SP_IDS.map((id) => {
    const tk = sp.tasks[id], done = tk.phase === 'done';
    const st = done ? chip('t-ok', esc(t('sp_ok'))) : tk.skipped ? chip('t-mute', esc(t('sp_skipped'))) : '';
    return `<li class="sp-item"><div class="sp-head">${ic(SP_ICON[id])}<b>${esc(t('sp_' + id))}</b><span class="sp"></span>${st}</div>
      ${tk.phase === 'error' ? errBox(tk.err) : ''}${done ? `<div>${spSummary(id, tk)}</div>` : ''}
      <div class="row"><button class="btn ${done || tk.skipped ? '' : 'primary'} big" data-act="sp-run" data-arg="${id}" ${spOff() ? 'disabled' : ''}>${ic('mic')}${esc(t(done || tk.phase === 'error' ? 'rerecord' : 'start'))}</button>${done || tk.skipped ? '' : `<button class="link" data-act="sp-skip" data-arg="${id}">${esc(t('skip'))}</button>`}</div></li>`;
  }).join('')}</ul>`;
}
function spBody() {
  const sp = S.ci.sp, id = sp.active, tk = id ? sp.tasks[id] : null;
  if (!id) {
    const all = SP_IDS.every((x) => sp.tasks[x].phase === 'done' || sp.tasks[x].skipped);
    return `<p class="big-instr">${esc(t(all ? 'sp_tasks_done' : 'lang_intro'))}</p>
      ${spOff() ? `<div class="callout warn">${ic('alert')}<div><b>${esc(t('sp_unavail_t'))}</b>${esc(t('sp_unavail_d'))}</div></div>` : ''}${spList()}
      <div class="row">${all ? '' : `<button class="link" data-act="sp-skip-all">${esc(t('sp_skip_all'))}</button>`}</div>`;
  }
  const busy = tk.phase === 'upload' || tk.phase === 'proc';
  const instr = tk.phase === 'story' ? t('sp_story_i') : id === 'recall' ? t('sp_retell') : t('sp_' + id + '_i');
  const def = spDef(id);
  const visual = id === 'picture_b' ? SCENE_B : tk.phase === 'story' ? `<div class="story" lang="${Lang.get()}">${esc(def.story || '')}</div>` : '';
  const stoppable = id !== 'fluency';
  return `<p class="big-instr">${esc(instr)}</p>${visual}
    ${id === 'fluency' && tk.phase !== 'story' ? `<p class="sub">${esc(t('sp_fixed'))}</p>` : ''}
    <div id="liveInfo" style="display:grid;gap:10px">${spLive()}</div>
    <div class="row" style="justify-content:center">${tk.phase === 'story' ? `<button class="btn primary big" data-act="sp-hide">${esc(t('sp_hide'))}</button>` : ''}
      ${tk.phase === 'rec' && stoppable ? `<button class="btn primary big" id="spStop" data-act="sp-stop" ${tk.t >= tk.min ? '' : 'disabled'}>${ic('stop')}${esc(t('sp_finish'))}</button>` : ''}
      ${!busy ? `<button class="btn big" data-act="sp-cancel">${ic('back')}${esc(t('cancel'))}</button>` : ''}</div>`;
}
function spLive() {
  const sp = S.ci.sp, id = sp.active;
  if (!id) return '';
  const tk = sp.tasks[id];
  if (tk.phase === 'count') return `<p class="big-instr" style="text-align:center">${esc(t('v_count', { n: tk.t }))}</p>`;
  if (tk.phase === 'rec') return `<div class="livechips">${chip('t-crit', '● ' + esc(t('v_rec')))}${chip('t-mute', mmss(tk.t) + ' / ' + mmss(tk.total))}${tk.level < 0.003 ? chip('t-warn', esc(t('v_quiet'))) : chip('t-ok', esc(t('v_good')))}</div>
    <div class="meter big" aria-hidden="true"><i style="width:${Math.min(100, (tk.t / tk.total) * 100)}%"></i></div><div class="meter" aria-hidden="true"><i style="width:${Math.min(100, tk.level * 800)}%"></i></div>`;
  if (tk.phase === 'upload' || tk.phase === 'proc') return `<p class="sub" style="text-align:center;margin:0">${esc(t(tk.phase === 'upload' ? 'v_upload' : 'sp_wait'))}</p><div class="meter big"><i style="width:${tk.phase === 'upload' ? 15 : 60}%"></i></div>`;
  return '';
}

function ciBody() {
  const c = S.ci, p = S.profile || { name: '' }, first = (p.name || '').split(/\s+/)[0] || '', k = CI_STEPS[c.step][0];
  if (k === 'start') {
    return `<p class="big-instr">${esc(t('hello', { name: first }))}</p>
    <ul class="tasks" style="background:var(--surface-2)">${[['game', 'w_gaze'], ['mic', 'w_voice'], ['file', 'w_lang']].map((x) => `<li>${ic(x[0])}<span><b>${esc(t(x[1] + '_t'))}</b><br><span class="muted">${esc(t(x[1] + '_d'))}</span></span></li>`).join('')}</ul>
    <div class="callout info">${ic('lock')}<div><b>${esc(t('w_privacy_t'))}</b>${esc(t('w_privacy'))}</div></div>
    <div class="callout lav">${ic('users')}<div><b>${esc(t('w_helper_t'))}</b>${esc(t('w_helper', { name: first || '…' }))}</div></div>
    <button class="consent" data-act="consent" role="checkbox" aria-checked="${c.consent ? 'true' : 'false'}"><i>${c.consent ? ic('tick') : ''}</i><span>${esc(t('w_consent'))}</span></button>`;
  }
  if (k === 'room') {
    const r = c.room;
    if (r.state === 'idle') {
      return `<p class="big-instr">${esc(t('room_intro'))}</p><p class="sub">${esc(t('room_sub'))}</p>
      <div class="card" style="background:var(--surface-2);box-shadow:none"><b style="font-size:1.35rem">${esc(t('glasses_q'))}</b>
        <div class="seg" role="group" aria-label="${esc(t('glasses_q'))}" style="margin-top:8px"><button data-act="glasses" data-arg="1" aria-pressed="${c.glasses === true}">${esc(t('yes'))}</button><button data-act="glasses" data-arg="0" aria-pressed="${c.glasses === false}">${esc(t('no'))}</button></div>
        ${c.glasses ? `<p class="sub" style="margin-top:8px">${esc(t('glasses_tip'))}</p>` : ''}</div>
      ${r.err ? errBox(r.err) : ''}<div class="row"><button class="btn primary big" data-act="room-run">${ic('eye')}${esc(t('allow'))}</button></div>`;
    }
    return `<p class="big-instr">${esc(t(r.pass ? 'room_ok' : 'room_run'))}</p>
    <div class="row" style="align-items:flex-start;gap:20px">${camBox('', '', 300)}<div style="flex:1;min-width:260px">${roomItems(r.items)}</div></div>
    <p class="sub">${esc(t('room_dist'))}</p>
    <div class="row"><button class="btn" data-act="room-run">${esc(t('recheck'))}</button>${r.pass || r.state !== 'done' ? '' : `<button class="link" data-act="room-force">${esc(t('force'))}</button>`}</div>`;
  }
  if (k === 'gaze') {
    const g = c.gaze;
    return `<p class="big-instr">${esc(t(g.phase === 'done' ? 'gaze_done' : 'gaze_instr'))}</p>
    ${g.phase === 'idle' ? `<ol class="next">${['gaze_s1', 'gaze_s2', 'gaze_s3'].map((x, i) => `<li><span class="n">${i + 1}</span><span>${esc(t(x))}</span></li>`).join('')}</ol>` : ''}
    <div class="gaze" id="gazeStage" aria-live="polite">${gazeStage()}</div>
    <div class="row" style="justify-content:center">${camBox('', '', 160)}</div>
    <div id="liveInfo" style="display:grid;gap:10px">${gazeLive()}</div>
    ${g.err ? errBox(g.err) : ''}
    <div class="row" style="justify-content:center">${g.phase === 'running' ? `<button class="btn big" data-act="gaze-stop">${ic('stop')}${esc(t('stop'))}</button>` : `<button class="btn primary big" data-act="gaze-run">${ic('play')}${esc(t(g.phase === 'done' ? 'again' : 'start'))}</button>`}${g.phase === 'running' ? '' : skipLink('gaze')}</div>`;
  }
  if (k === 'voice') {
    const v = c.voice, busy = ['count', 'rec'].includes(v.phase);
    return `<p class="big-instr">${esc(t(v.phase === 'done' ? 'v_done' : 'voice_instr'))}</p>${SCENE}
    <div class="row" style="justify-content:center">${camBox('', '', 150)}</div>
    <p class="sub">${esc(t('voice_sub'))} ${esc(t('voice_cam'))}</p>
    <div id="liveInfo" style="display:grid;gap:10px">${voiceLive()}</div>
    ${v.err ? errBox(v.err) : ''}
    <div class="row" style="justify-content:center">${busy ? `<button class="btn big" data-act="voice-cancel">${ic('stop')}${esc(t('cancel'))}</button>` : ['upload', 'proc'].includes(v.phase) ? '' : `<button class="btn primary big" data-act="voice-run">${ic('mic')}${esc(t(v.phase === 'done' ? 'rerecord' : 'talk'))}</button>`}${['idle', 'error', 'done'].includes(v.phase) ? skipLink('voice') : ''}</div>`;
  }
  if (k === 'speech') return spBody();
  /* done */
  const d = c.done;
  if (d.loading) return `<p class="big-instr">${esc(t('fin_prep'))}</p><div class="meter big"><i style="width:60%"></i></div>`;
  if (d.err) return `<p class="big-instr">${esc(t('fin_err'))}</p>${errBox(d.err)}<div class="row"><button class="btn primary" data-act="ci-finish">${esc(t('retry'))}</button></div>`;
  const R = S.results, ok = R && R.overall.available;
  const left = R ? ['eye', 'gaze'].filter((x) => R[x].excluded) : [];
  const un = ok && isUnclear(R);
  return `<p class="big-instr">${esc(t(!ok ? 'fin_none' : un ? 'fin_unclear' : 'fin_ok'))}</p>
    ${ok ? `<div class="row" style="gap:20px;flex-wrap:nowrap;align-items:center">${ring(R.overall.score, un ? 'N/A' : R.overall.level)}<div style="display:grid;gap:6px"><div>${bandChip(R)}</div><p>${esc(un ? t('fin_unclear_d') : lv(R.overall.level).tip)}</p></div></div>
      ${un ? `<div class="callout warn">${ic('alert')}<div><b>${esc(t('fin_unclear_t'))}</b>${esc(t('fin_unclear_d'))}</div></div>` : isLimited(R) ? `<div class="callout info">${ic('info')}<div><b>${esc(t('fin_limited_t'))}</b>${esc(t('fin_limited'))}</div></div>` : ''}` :
      `<div class="callout warn">${ic('alert')}<div><b>${esc(t('fin_none_t'))}</b>${esc(t('fin_none_d'))}</div></div>`}
    ${R && R.eye && R.eye.context === 'voice' ? `<div class="callout info">${ic('eye')}<div><b>${esc(t('fin_debrief_t'))}</b>${esc(t('fin_debrief'))}</div></div>` : ''}
    ${left.map((x) => `<div class="callout crit">${ic('alert')}<div><b>${esc(TESTS[x][0])}</b>${esc(t('q_poor_note'))}</div></div>`).join('')}`;
}

function gazeStage() {
  const g = S.ci.gaze, st = g.st;
  if (g.phase === 'done' && g.res) {
    const r = g.res;
    return r.tracking_lost ? `<div class="msg" style="top:40%;bottom:auto">${esc(t('gz_lost'))}</div>` : `<div class="msg" style="top:40%;bottom:auto">${ic('ok', 'style="width:40px;height:40px;color:var(--mint-i)"')}<br>${esc(t('gz_recorded', { n: r.trials }))}</div>`;
  }
  if (!st || g.phase === 'idle') return `<span class="cross">+</span><div class="msg">${esc(t('gz_idle'))}</div>`;
  const dot = (x) => `<span class="dot" style="left:${x}%"></span>`;
  if (st.state === 'CALIBRATION') {
    if (st.calibration_failed) return `<span class="cross">+</span><div class="msg">${esc(t('gz_calfail'))}</div>`;
    const s = st.calibration_stage, x = s === 'LEFT' ? 10 : s === 'RIGHT' ? 90 : 50;
    return `<div class="top-msg">${esc(t('gz_ready'))}</div>${dot(x)}<div class="msg">${esc(t(s === 'CENTER' ? 'gz_mid' : s === 'LEFT' ? 'gz_left' : 'gz_right'))} · ${Math.ceil(st.calibration_remaining_s || 0)}</div>`;
  }
  if (st.state === 'STIMULUS') return `${dot(st.stimulus === 'LEFT' ? 10 : 90)}<div class="msg">${esc(t('gz_dot'))}</div>`;
  return `<span class="cross">+</span><div class="top-msg">${esc(t('gz_round', { n: Math.min(st.trial + 1, st.total_trials), m: st.total_trials }))}</div><div class="msg">${esc(t('gz_cross'))}</div>`;
}
function gazeLive() {
  const g = S.ci.gaze, st = g.st;
  if (g.phase === 'done' && g.res) {
    const r = g.res, si = r.score_info || {};
    return si.available ? `<div class="livechips">${chip(lv(si.level).cls, esc(TESTS.gaze[0]) + ' ' + fmt(si.score) + '% · ' + esc(si.level))}</div>${qBlock(r.quality)}`
      : `<div class="callout warn">${ic('alert')}<div><b>${esc(t('gz_few_t'))}</b>${esc(t(r.tracking_lost ? 'gz_few_lost' : 'gz_few'))}</div></div>${qBlock(r.quality)}`;
  }
  if (!st) return '';
  return `<div class="livechips">${chip(st.face_detected === false ? 't-warn' : 't-ok', esc(t(st.face_detected === false ? 'face_not' : 'face_seen')))}${chip('t-mute', esc(st.state === 'CALIBRATION' ? t('gz_calib') : t('gz_round_chip', { n: Math.min(st.trial + (st.state === 'STIMULUS' ? 1 : 0), st.total_trials), m: st.total_trials })))}</div>${qHint(st.quality && st.quality.issue)}`;
}

function voiceLive() {
  const v = S.ci.voice;
  if (v.phase === 'count') return `<p class="big-instr" style="text-align:center">${esc(t('v_count', { n: v.t }))}</p>`;
  if (v.phase === 'rec') return `<div class="livechips">${chip('t-crit', '● ' + esc(t('v_rec')))}${chip('t-mute', mmss(v.t) + ' / ' + mmss(v.total))}${v.level < 0.003 ? chip('t-warn', esc(t('v_quiet'))) : chip('t-ok', esc(t('v_good')))}</div>
    <div class="meter big" aria-hidden="true"><i style="width:${Math.min(100, (v.t / v.total) * 100)}%"></i></div><div class="meter" aria-hidden="true"><i style="width:${Math.min(100, v.level * 800)}%"></i></div>`;
  if (v.phase === 'upload' || v.phase === 'proc') return `<p class="sub" style="text-align:center;margin:0">${esc(v.phase === 'proc' && Lang.get() === 'en' ? (v.step || t('v_upload')) : t(v.phase === 'proc' ? 'v_proc' : 'v_upload'))}</p><div class="meter big"><i style="width:${v.pct || 5}%"></i></div><p class="sub" style="text-align:center;margin:0">${esc(t('v_wait'))}</p>`;
  if (v.phase === 'done' && v.res) return `<div class="livechips">${chip(lv(v.res.risk_category).cls, esc(TESTS.voice[0]) + ' ' + fmt(v.res.risk_pct, 1) + '% · ' + esc(v.res.risk_category))}</div>`;
  return '';
}

function viewCheckin() {
  const c = S.ci, last = c.step === CI_STEPS.length - 1, k = CI_STEPS[c.step][0];
  const running = (k === 'gaze' && c.gaze.phase === 'running') || (k === 'voice' && ['count', 'rec', 'upload', 'proc'].includes(c.voice.phase)) || (k === 'speech' && !!c.sp.active);
  return head('Check-in', t('step_of', { n: c.step + 1, m: CI_STEPS.length }) + ': ' + t(CI_STEPS[c.step][1])) +
    `<section class="card ci" style="max-width:900px">${ciTools()}<ol class="flowbar" style="grid-template-columns:repeat(${CI_STEPS.length},minmax(0,1fr))" aria-label="Progress">${CI_STEPS.map((s, i) => `<li class="${i < c.step ? 'done' : i === c.step ? 'now' : ''}"><i></i><span>${esc(t(s[1]))}</span></li>`).join('')}</ol>
    <div id="flow" style="display:grid;gap:16px;margin-top:14px">${ciBody()}</div>
    <div class="flownav">${c.step > 0 && !last ? `<button class="btn" data-act="ci-back" ${running ? 'disabled' : ''}>${ic('back')}${esc(t('back'))}</button>` : ''}<button class="link" data-act="ci-leave">${esc(t('leave'))}</button><span class="sp"></span>
    ${last ? `<button class="btn primary big" data-act="ci-results" ${S.results && !c.done.loading ? '' : 'disabled'}>${esc(t('results'))}${ic('arrow')}</button>` : `<button class="btn primary big" data-act="ci-next" ${ciCanNext() && !running ? '' : 'disabled'}>${esc(t('next'))}${ic('arrow')}</button>`}</div></section>`;
}

/* ================= RESULTS ================= */
function earChart(series, blinkTimes) {
  if (!series || series.length < 2) return '';
  const W = 640, H = 150, pl = 34, pb = 22, pt = 8, pr = 8;
  const tmax = Math.max(...series.map((p) => p[0])) || 1;
  const vals = series.map((p) => p[1]);
  const lo = Math.max(0, Math.min(...vals) - 0.02), hi = Math.max(...vals) + 0.02;
  const X = (t) => pl + (t / tmax) * (W - pl - pr), Y = (v) => pt + (1 - (v - lo) / (hi - lo)) * (H - pt - pb);
  const path = series.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join('');
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => `<text x="${X(tmax * f).toFixed(1)}" y="${H - 5}" font-size="10" fill="#5F7776" text-anchor="middle">${Math.round(tmax * f)}s</text>`).join('');
  const marks = (blinkTimes || []).map((t) => `<line x1="${X(t).toFixed(1)}" x2="${X(t).toFixed(1)}" y1="${pt}" y2="${H - pb}" stroke="#EBB27A" stroke-opacity=".55"/>`).join('');
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Eye openness over time, with each blink marked" style="width:100%;height:auto"><line x1="${pl}" x2="${W - pr}" y1="${H - pb}" y2="${H - pb}" stroke="#D6E6E1"/>${marks}<path d="${path}" fill="none" stroke="#52AB9A" stroke-width="1.6"/>${ticks}<text x="4" y="${pt + 8}" font-size="10" fill="#5F7776">EAR</text></svg><div class="legend"><span>Line: eye openness (EAR)</span><span style="color:#B9803F">Orange lines: blinks</span></div>`;
}

/* ---- speech content results ---- */
const SP_NAMES = { picture_a: 'Picture 1 (spoken during the voice test)', picture_b: 'Picture 2 (kitchen)', fluency: 'Animal naming (1 minute)', recall: 'Story retelling' };
const SP_WHY = { too_little_speech: 'Very little speech was heard, so the numbers are not reliable.', low_asr_confidence: 'The words were hard to recognise, so the numbers are not reliable.' };
const hasSpeech = (R) => !!(R && R.speech && R.speech.available);
function spCard(id, r) {
  const f = r.features || {};
  const grid = r.kind === 'fluency'
    ? [['Different animals', fmt(f.animals_unique)], ['Repeated', fmt(f.perseverations)], ['Other words', fmt(f.other_words)], ['Recognition', f.asr_confidence == null ? '—' : fmt(f.asr_confidence * 100) + '%']]
    : [['Words', fmt(f.n_words)], ['Speech rate', fmt(f.words_per_min) + '/min'], ['Word variety', fmt(f.mattr, 2)], ['Fillers', fmt(f.fillers_per_100w, 1) + '/100'], ['Repeated words', f.repeat_ratio == null ? '—' : fmt(f.repeat_ratio * 100) + '%'], ['Long pauses', fmt(f.long_pause_count)], ['Recognition', f.asr_confidence == null ? '—' : fmt(f.asr_confidence * 100) + '%']];
  const u = r.units, labels = (u && u.labels) || {};
  const unitsHtml = u && r.kind !== 'fluency' ? `<h3 style="margin-top:14px;font-size:1rem">${r.kind === 'recall' ? 'Parts of the story remembered' : 'Things named in the picture'}: ${fmt(u.named.length)} of ${fmt(u.total)}</h3><div class="livechips" style="margin-top:6px">${u.named.map((x) => chip('t-ok', esc(labels[x] || x))).join('')}${u.missed.map((x) => chip('t-mute', esc(labels[x] || x))).join('')}</div><p class="small muted">Green: said. Grey: not said.</p>` : '';
  const animals = r.animals && r.kind === 'fluency' ? `<div class="livechips" style="margin-top:10px">${(r.animals.names || []).map((x) => chip((r.animals.repeated || []).includes(x) ? 't-warn' : 't-ok', esc(x))).join('')}</div>` : '';
  const inds = (r.indicators || []).length ? `<ul class="next" style="margin-top:10px">${r.indicators.map((i) => `<li>${ic('flag')}<span>${esc(i.label)}</span></li>`).join('')}</ul>` : (r.reliable ? '<p class="small" style="margin-top:10px">Nothing outside the rule-of-thumb limits.</p>' : '');
  return `<section class="card c6"><div class="row">${ic('mic')}<h2 style="font-size:1.1rem">${esc(SP_NAMES[id] || id)}</h2><span class="sp"></span>${r.reliable ? chip('t-ok', 'Usable') : chip('t-warn', 'Not reliable')}</div>
    ${r.reliable ? '' : `<div class="callout warn" style="margin-top:10px">${ic('alert')}<div>${esc(SP_WHY[r.reason] || 'Not enough to analyse.')}</div></div>`}
    <div style="margin-top:12px">${mini(grid)}</div>${unitsHtml}${animals}${inds}
    ${r.transcript ? `<details class="faq" style="margin-top:12px"><summary>What we heard (${esc(r.language === 'ml' ? 'Malayalam' : 'English')})</summary><div class="a" lang="${esc(r.language)}">${esc(r.transcript)}</div></details>` : ''}</section>`;
}
function speechSection(R) {
  const sp = R.speech, ids = ['picture_a', 'picture_b', 'fluency', 'recall'].filter((id) => sp.tasks[id]);
  const cards = ids.map((id) => {
    const r = sp.tasks[id];
    if (r.status !== 'done') return `<section class="card c6"><div class="row">${ic('mic')}<h2 style="font-size:1.1rem">${esc(SP_NAMES[id])}</h2><span class="sp"></span>${chip('t-mute', r.status === 'unavailable' ? 'Not available' : 'No result')}</div><p class="sub" style="margin-top:8px">${esc(r.error || 'This recording could not be analysed.')}</p></section>`;
    return spCard(id, r);
  }).join('');
  return `<div class="callout lav">${ic('flag')}<div><b>Experimental. Not part of the overall score.</b>${esc(sp.note)}</div></div>
    <section class="card" style="margin-top:14px"><div class="row" style="gap:16px;align-items:center">${ic('flag')}<div><h2 style="font-size:1.1rem">${fmt(sp.signals.fired)} of ${fmt(sp.signals.applicable)} checks outside the usual limits</h2><p class="sub">Counted over the recordings that could be read. This is a count of hints, not a risk score.</p></div></div></section>
    <div class="grid" style="margin-top:14px">${cards}</div>`;
}

function testTile(k, t) {
  const [name, icon] = TESTS[k];
  return `<button class="tile" style="--mb:var(--surface-2)" data-act="rtab" data-arg="details"><span class="row" style="flex-wrap:nowrap">${ic(icon)}<b>${name}</b></span>${t.available ? `<span class="num" style="font-size:1.6rem;font-weight:700">${fmt(t.score)}%</span>${chip(lv(t.level).cls, esc(t.level))}` : t.excluded ? `<span class="muted">Poor picture</span>${chip('t-warn', 'Not counted')}` : `<span class="muted">Not done</span>${chip('t-mute', 'Skipped')}`}</button>`;
}

function viewResults() {
  const R = latestResults();
  if (!R) return head('Results') + empty('No result yet', 'Your result appears here after the first check-in.', 'Start a check-in', 'go', 'checkin');
  const o = R.overall, tab = S.rtab;
  if (!o.available) return head('Results') + empty('Nothing to score', 'Every test was skipped or stopped early.', 'Try again', 'go', 'checkin') + (hasSpeech(R) ? `<h2 style="margin:18px 0 8px">Language tasks</h2>${speechSection(R)}` : '');
  const L = lv(o.level), ex = R.explanation || {};
  const contrib = (ex.contributions || []).filter((c) => c.contribution > 0).slice(0, 8);
  const tabs = [['overview', 'Overview'], ['details', 'Test details']].concat(hasSpeech(R) ? [['speech', 'Language']] : [], [['method', 'How it works']]);
  let body = '';
  if (tab === 'overview') {
    body = `${certaintyCard(R)}<div class="grid"><section class="card c6"><div class="row" style="gap:20px;flex-wrap:nowrap;align-items:center">${ring(o.score, isUnclear(R) ? 'N/A' : o.level)}<div style="display:grid;gap:8px"><p class="eyebrow">Overall screening score</p><div>${bandChip(R)}</div><p class="small muted">Based on: ${o.used.map((u) => TESTS[u][0]).join(' + ')}</p></div></div>${isUnclear(R) ? '' : bandScale(o.level)}<p style="margin-top:14px">${esc(isUnclear(R) ? 'Not clear enough to rely on a band. See the reasons above.' : L.tip)}</p></section>
      <section class="card c6"><h2>What shaped the score</h2><p class="sub">Longer bars pushed the score up. ${esc(ex.summary || '')}</p><div style="margin-top:14px">${contrib.length ? bars(contrib.map((c) => ({ label: c.label, value: c.contribution, text: fmt(c.contribution, 1) })), contrib[0].contribution) : '<p class="muted">Nothing pushed the score up.</p>'}</div></section></div>
      <div class="tiles" style="margin-top:0">${['eye', 'gaze', 'voice'].map((k) => testTile(k, R[k])).join('')}</div>${trendCard()}`;
  } else if (tab === 'speech' && hasSpeech(R)) {
    body = speechSection(R);
  } else if (tab === 'details') {
    const e = R.eye, g = R.gaze, v = R.voice;
    body = `<div class="grid">
    <section class="card c6"><div class="row">${ic('eye')}<h2>Blink analysis</h2><span class="sp"></span>${e.available ? chip(lv(e.level).cls, fmt(e.score) + '% · ' + esc(e.level)) : e.excluded ? chip('t-warn', 'Not counted') : chip('t-mute', 'Not done')}</div>
      ${e.available ? `<div style="margin-top:12px">${mini([['Blinks', fmt(e.total_blinks)], ['Rate', fmt(e.blink_rate, 1) + '/min'], ['Eye openness', fmt(e.openness_pct) + '%'], ['Micro-sleeps', fmt(e.micro_sleeps)], ['Partial blinks', fmt(e.partial_blinks)], ['Window', fmt(e.measurement_window_s) + ' s']])}</div>
      <p class="small muted" style="margin-top:8px">${esc(e.context === 'voice' ? 'Measured while describing the picture (the first ' + fmt(e.warmup_s) + ' s plus 5 s of set-up were not counted). ' : '')}Normal blink rate at rest is about 12 to 25 per minute. It changes with the task, lower when reading and higher when talking, so compare only with check-ins done the same way.</p>${(e.factors || []).length ? `<ul class="next" style="margin-top:10px">${e.factors.map((f) => `<li>${ic('flag')}<span>${esc(f)}</span></li>`).join('')}</ul>` : '<p class="small" style="margin-top:10px">Nothing unusual in the blink pattern.</p>'}<div style="margin-top:12px">${earChart(e.ear_series, e.blink_times)}</div>${qLine(e.quality)}` : e.excluded ? excludedNote('blink analysis') + qLine(e.quality) : '<p class="sub">This test was skipped or did not collect enough data.</p>'}</section>
    <section class="card c6"><div class="row">${ic('game')}<h2>Gaze test</h2><span class="sp"></span>${g.available ? chip(lv(g.level).cls, fmt(g.score) + '% · ' + esc(g.level)) : g.excluded ? chip('t-warn', 'Not counted') : chip('t-mute', 'Not done')}</div>
      ${g.available ? `<div style="margin-top:12px">${mini([['Rounds', fmt(g.trials)], ['Correct', fmt(g.accuracy) + '%'], ['Reaction', fmt(g.avg_reaction_time, 2) + ' s'], ['Eye speed', fmt(g.avg_saccade_speed) + ' px/s']])}</div>
      ${(g.factors || []).length ? `<ul class="next" style="margin-top:10px">${g.factors.map((f) => `<li>${ic('flag')}<span>${esc(f)}</span></li>`).join('')}</ul>` : '<p class="small" style="margin-top:10px">Eye movements were within the usual range.</p>'}
      ${(g.reaction_times || []).length ? `<h3 style="margin-top:14px;font-size:1rem">Reaction time per round</h3><div style="margin-top:8px">${bars(g.reaction_times.map((t, i) => ({ label: 'Round ' + (i + 1), value: t, text: fmt(t, 2) + ' s' })), Math.max(1.5, ...g.reaction_times))}</div>` : ''}${qLine(g.quality)}` : g.excluded ? excludedNote('gaze test') + qLine(g.quality) : `<p class="sub">${g.tracking_lost ? 'The camera lost the face during this test.' : 'This test was skipped or had too few rounds (5 are needed).'}</p>`}</section>
    <section class="card c6"><div class="row">${ic('mic')}<h2>Voice test</h2><span class="sp"></span>${v.available ? chip(lv(v.level).cls, fmt(v.score, 1) + '% · ' + esc(v.level)) : chip('t-mute', 'Not done')}</div>
      ${v.available ? `<div style="margin-top:12px">${mini([['Jitter', fmt(v.metrics.jitter, 4)], ['Shimmer', fmt(v.metrics.shimmer, 3)], ['HNR', fmt(v.metrics.HNR, 1) + ' dB'], ['Silence', fmt(v.metrics.frac_silence) + '%'], ['Speech rate', fmt(v.metrics.speech_rate, 2) + '/s'], ['Pitch change', fmt(v.metrics.pitch_variability, 1) + ' Hz']])}</div>
      ${(v.key_indicators || []).length ? `<ul class="next" style="margin-top:10px">${v.key_indicators.map((f) => `<li>${ic('flag')}<span>${esc(f)}</span></li>`).join('')}</ul>` : '<p class="small" style="margin-top:10px">No unusual voice indicators.</p>'}
      ${(v.feature_contributions || []).length ? `<h3 style="margin-top:14px;font-size:1rem">Voice features that mattered most</h3><div style="margin-top:8px">${bars(v.feature_contributions.map((f) => ({ label: f.label, value: f.fraction, text: fmt(f.fraction * 100) + '%' })), 1)}</div>` : ''}${audioLine(v.audio_quality)}` : '<p class="sub">This test was skipped or did not finish.</p>'}</section></div>`;
  } else {
    body = `<div class="grid"><section class="card c6"><h2>The three tests</h2><ul class="next" style="margin-top:12px">${[['eye', '<b>Blink:</b> measured quietly while the person describes the picture, so it is not a task of its own. The first seconds are not counted. Blink rate, pattern, long closures and partial blinks make a 0–100 score. The normal range used is for resting eyes and may not fit talking exactly.'], ['game', '<b>Gaze:</b> after a left-centre-right calibration, 10 dots appear on the sides. Reaction time, correct looks and eye speed make a 0–100 score.'], ['mic', '<b>Voice:</b> speech features (tone steadiness, pauses, voice quality) go into a trained Random Forest model that gives a 0–100 score.']].map((t) => `<li>${ic(t[0])}<span>${t[1]}</span></li>`).join('')}</ul></section>
    <section class="card c6"><h2>Putting them together</h2><p class="sub">Each test has a weight: voice 40%, blink 35%, gaze 25%. If a test was skipped, the others are re-weighted so the score still adds up to 100%.</p>
      <div style="margin-top:12px">${bars([['Voice', 40], ['Blink', 35], ['Gaze', 25]].map((w) => ({ label: w[0], value: w[1], text: w[1] + '%' })), 40)}</div>
      <p class="small muted" style="margin-top:10px">Bands: ${BANDS.map((b) => `${b.toLowerCase()} ${BAND_RANGE[b]}`).join(' · ')}</p></section>
    <section class="card c6"><h2>Known limits</h2><ul class="next" style="margin-top:12px"><li>${ic('info')}<span>The voice model reached 63.7% accuracy, 75% specificity and 52.5% sensitivity on its test data. About half of real cases can be missed.</span></li><li>${ic('info')}<span>The blink and gaze scores use ranges from published studies. They have not been checked against labelled patients.</span></li><li>${ic('info')}<span>The combined weights have not been validated clinically.</span></li><li>${ic('info')}<span>The language tasks turn speech into text on the server, then count things like how many parts of a picture were named, repeated words and pauses. Their limits are rule-of-thumb values with no patient data behind them, so they are shown separately and are not in the overall score.</span></li></ul></section>
    <section class="card c6"><h2>Picture quality check</h2><p class="sub">While the eye tests run, the app measures glare on glasses, light, sharpness, whether the face stays in view, and the camera frame rate. If the picture was poor, that test is not counted in the overall score and you are asked to repeat it. The limits are starting values and need tuning on real recordings.</p></section>
    <section class="card c6"><h2>Things that change the result</h2><ul class="next" style="margin-top:12px">${[['sun', 'Poor light, or glare on glasses (tilt the screen)'], ['mic', 'Noise in the room'], ['clock', 'Tiredness, illness, or low mood'], ['users', 'Someone helping during a task']].map((t) => `<li>${ic(t[0])}<span>${t[1]}</span></li>`).join('')}</ul></section></div>`;
  }
  return head('Results', `${esc(S.lastWhen || 'This session')}${S.profile ? ' · ' + esc(S.profile.name) : ''}`, `<div class="row"><button class="btn" data-act="go" data-arg="reports">${ic('file')}Report</button><button class="btn primary" data-act="go" data-arg="checkin">${ic('play')}New check-in</button></div>`) +
    `<div class="tabs" role="tablist">${tabs.map(([k, l]) => `<button role="tab" data-act="rtab" data-arg="${k}" aria-selected="${tab === k}">${l}</button>`).join('')}</div>${body}
    <div class="callout lav">${ic('shield')}<div><b>Screening only</b>${esc(R.disclaimer)}</div></div>`;
}

/* ================= HISTORY ================= */
function trendChart(h) {
  const pts = h.slice().reverse().filter((x) => x.score != null);
  if (pts.length < 2) return '';
  const W = 640, H = 170, pl = 34, pb = 24, pt = 10, pr = 12;
  const X = (i) => pl + (i / (pts.length - 1)) * (W - pl - pr), Y = (v) => pt + (1 - v / 100) * (H - pt - pb);
  const grid = [0, 20, 40, 60, 80, 100].map((v) => `<line x1="${pl}" x2="${W - pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="#D6E6E1"/><text x="${pl - 6}" y="${Y(v) + 3}" font-size="10" fill="#5F7776" text-anchor="end">${v}</text>`).join('');
  const path = pts.map((p, i) => (i ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(p.score).toFixed(1)).join('');
  const dots = pts.map((p, i) => `<circle cx="${X(i).toFixed(1)}" cy="${Y(p.score).toFixed(1)}" r="4.5" fill="${lv(p.level).color}" stroke="#2F4647" stroke-width="1"/>`).join('');
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Overall score over time" style="width:100%;height:auto">${grid}<path d="${path}" fill="none" stroke="#52AB9A" stroke-width="2"/>${dots}</svg>`;
}
function viewHistory() {
  const h = S.history;
  if (!h.length) return head('History') + empty('No check-ins yet', 'Each finished check-in is listed here so you can see changes over time.', 'Start a check-in', 'go', 'checkin');
  return head('History', 'Saved on this device only.', `<button class="btn" data-act="clear-history">Clear history</button>`) +
    `${trendCard()}<section class="card" style="margin-top:14px"><h2>Overall score over time</h2><p class="sub">Higher means more signals outside the usual range.</p><div style="margin-top:10px">${trendChart(h) || '<p class="muted">Do at least two check-ins to see a trend.</p>'}</div></section>
    <section class="card"><h2>Check-ins</h2>${h.map((x) => `<div class="hist-row"><div><b>${esc(x.when)}</b><br><span class="small muted">${esc(x.name || '')}</span></div><div>${x.score != null ? (x.rec && x.rec.certainty === 'unclear' ? chip('t-warn', fmt(x.score) + '% · Unclear') : chip(lv(x.level).cls, fmt(x.score) + '% · ' + esc(x.level))) : chip('t-mute', 'No score')}</div><div class="sc row">${['eye', 'gaze', 'voice'].map((k) => chip('t-mute', TESTS[k][0].split(' ')[0] + ' ' + (x[k] != null ? fmt(x[k]) + '%' : '—'))).join('')}</div></div>`).join('')}</section>`;
}

/* ================= REPORTS ================= */
function reportSpeech(sp) {
  const rows = ['picture_a', 'picture_b', 'fluency', 'recall'].filter((id) => sp.tasks[id] && sp.tasks[id].status === 'done').map((id) => {
    const r = sp.tasks[id], f = r.features;
    const main = r.kind === 'fluency' ? `${fmt(f.animals_unique)} different animals, ${fmt(f.perseverations)} repeated` : `${fmt(r.units.named.length)} of ${fmt(r.units.total)} parts named, ${fmt(f.words_per_min)} words/min`;
    return `<tr><td>${esc(SP_NAMES[id])}</td><td>${r.reliable ? main : 'Not reliable (' + esc((SP_WHY[r.reason] || '').replace(/, so the numbers.*/, '').toLowerCase()) + ')'}</td><td>${r.reliable ? fmt(r.signals.fired) + ' of ' + fmt(r.signals.applicable) : '—'}</td></tr>`;
  }).join('');
  return `<h3>Language tasks (experimental, not in the overall score)</h3><table class="tbl"><tr><th align="left">Task</th><th align="left">Result</th><th align="left">Checks outside limits</th></tr>${rows}</table><p class="fine">Based on speech-to-text, which can make mistakes, especially with accents and mixed languages. The limits are rule-of-thumb values, not validated on patients.</p>`;
}
function reportTrend() {
  const T = S.trend, h = S.history[0];
  if (!T || !h || T.when !== h.when) return '';
  const d = T.data;
  if (d.trend === 'unclear') return '';
  const ch = d.metrics.filter((m) => m.change !== 'same').map((m) => `${esc(m.label)} ${m.change} than your baseline (${fmt(m.current, 1)} now, ${fmt(m.baseline, 1)} before)`);
  return `<p class="fine">Compared with ${fmt(d.n_matching)} of the person's own earlier check-ins: ${esc(d.headline)}${ch.length ? ' ' + ch.join('; ') + '.' : ''}</p>`;
}
function reportHtml(R, p, when) {
  const o = R.overall, rows = ['eye', 'gaze', 'voice'].map((k) => `<tr><td>${TESTS[k][0]}</td><td>${R[k].available ? fmt(R[k].score, 1) + '%' : R[k].excluded ? 'Not counted' : 'Not done'}</td><td>${R[k].available ? esc(R[k].level) : R[k].excluded ? 'Poor picture quality' : '—'}</td></tr>`).join('');
  const ex = R.explanation || {}, top = (ex.contributions || []).filter((c) => c.contribution > 0).slice(0, 5);
  return `<div class="row"><b style="font-size:1.3rem">Dementia App screening report</b><span class="sp"></span><span class="fine">${esc(when || '')}</span></div>
  <div class="kvs"><div><span class="fine">Name</span><br><b>${esc(p ? p.name : '—')}</b></div><div><span class="fine">Age</span><br><b>${p && p.age ? esc(p.age) : '—'}</b></div><div><span class="fine">Glasses</span><br><b>${R.patient && R.patient.glasses != null ? (R.patient.glasses ? 'Yes' : 'No') : '—'}</b></div></div>
  <h3>Overall</h3><p><b>${fmt(o.score, 1)}%</b> (${isUnclear(R) ? 'unclear result, please repeat' : esc(o.level)}), based on ${o.used.map((u) => TESTS[u][0].toLowerCase()).join(', ')}.</p><p>${esc(isUnclear(R) ? 'The result is not clear enough to rely on a band.' : lv(o.level).tip)}</p>
  ${R.certainty && R.certainty.reasons && R.certainty.reasons.length ? `<p class="fine">Confidence: ${esc(R.certainty.level)}. ${R.certainty.reasons.map((r) => esc(r.text)).join(' ')}</p>` : ''}
  ${reportTrend(R)}
  <h3>Tests</h3><table class="tbl"><tr><th align="left">Test</th><th align="left">Score</th><th align="left">Level</th></tr>${rows}</table>
  ${top.length ? `<h3>Main drivers</h3><ul>${top.map((c) => `<li>${esc(c.label)} (${fmt(c.contribution, 1)} points)</li>`).join('')}</ul>` : ''}
  ${R.eye.available ? `<h3>Blink (measured while speaking)</h3><p>${fmt(R.eye.total_blinks)} blinks, ${fmt(R.eye.blink_rate, 1)} per minute, eye openness ${fmt(R.eye.openness_pct)}%, ${fmt(R.eye.micro_sleeps)} micro-sleeps, ${fmt(R.eye.partial_blinks)} partial blinks.${R.eye.quality ? ' Picture quality: ' + esc(R.eye.quality.grade) + '.' : ''}</p>` : ''}
  ${R.gaze.available ? `<h3>Gaze</h3><p>${fmt(R.gaze.trials)} rounds, ${fmt(R.gaze.accuracy)}% correct, reaction ${fmt(R.gaze.avg_reaction_time, 2)} s, eye speed ${fmt(R.gaze.avg_saccade_speed)} px/s.${R.gaze.quality ? ' Picture quality: ' + esc(R.gaze.quality.grade) + '.' : ''}</p>` : ''}
  ${R.voice.available ? `<h3>Voice</h3><p>Model score ${fmt(R.voice.score, 1)}% (${esc(R.voice.level)}). ${(R.voice.key_indicators || []).map(esc).join('; ')}</p>` : ''}
  ${hasSpeech(R) ? reportSpeech(R.speech) : ''}
  <hr><p class="fine">${esc(R.disclaimer)}</p>`;
}
function viewReports() {
  const R = latestResults();
  if (!R || !R.overall.available) return head('Reports') + empty('No report yet', 'A report is created after a check-in.', 'Start a check-in', 'go', 'checkin');
  return head('Reports', 'Share a clear summary with a doctor or family.', `<div class="row"><button class="btn" data-act="copy">${ic('copy')}Copy summary</button><button class="btn" data-act="csv">${ic('down')}Download CSV</button><button class="btn primary" data-act="print">${ic('file')}Print or save as PDF</button></div>`) +
    `<div class="callout info">${ic('info')}<div><b>Preview</b>“Print or save as PDF” opens your browser’s print window. Choose “Save as PDF” as the printer.</div></div><div class="sheet" id="sheet">${reportHtml(R, S.profile, S.lastWhen)}</div>`;
}
function reportText(R, p, when) {
  const d = document.createElement('div');
  d.innerHTML = reportHtml(R, p, when).replace(/<\/(p|h3|li|tr|div)>/g, '$&\n').replace(/<\/t[dh]>/g, '$& ');
  return d.textContent.replace(/[ \t]+\n/g, '\n').replace(/\n{2,}/g, '\n').trim();
}

/* ================= HELP / SETTINGS ================= */
function viewHelp() {
  const FAQ = [
    ['Is this a diagnosis?', 'No. It is a screening tool. It shows whether some signals are worth a doctor’s attention. Only a doctor can diagnose MCI or Alzheimer’s disease.'],
    ['How does it work?', 'An eye task (following a dot), a spoken picture description, and three language tasks. While you describe the picture the camera also measures blinking, so you do not need to think about it. The eye and voice tasks each give a 0–100 score and are combined into one overall score. The language tasks are shown separately.'],
    ['Who can see the pictures and voice?', 'Nobody. Camera pictures are analysed one at a time and not saved. The voice recording is deleted right after analysis. Only scores and measurements are kept, and history stays on this device.'],
    ['The camera or microphone does not start', 'Open the app at http://localhost:5000 (not an IP address) in Chrome, Edge or Firefox, and allow camera and microphone when asked. Close other apps that use the camera.'],
    ['The gaze test says calibration failed', 'Sit facing the camera in even light, keep your head still, and move only your eyes. Glasses glare can also cause this.'],
    ['Can I skip a test?', 'Yes. The score is then worked out from the tests you did, but it is less certain.'],
    ['How often should I check in?', 'There is no fixed rule. Many families repeat it every 3 to 6 months, or sooner if they notice changes.'],
  ];
  return head('Help', 'Plain answers and tips.', `<button class="btn primary" data-act="tour">${ic('play')}Take the tour</button>`) +
    `<div class="grid"><section class="card c6"><h2>Tips for a good check-in</h2><ul class="next" style="margin-top:12px">${[['sun', 'Sit facing a window or lamp. Avoid a bright window behind you.'], ['mic', 'Choose a quiet room. Switch off TV and fans.'], ['eye', 'Keep the screen at eye level, an arm’s length away.'], ['users', 'A helper may sit beside the person but should not give answers.'], ['clock', 'Rest first if tired. Do not test when unwell.']].map((t) => `<li>${ic(t[0])}<span>${t[1]}</span></li>`).join('')}</ul></section>
    <section class="card c6"><h2>Common questions</h2><div class="stack" style="gap:8px;margin-top:12px">${FAQ.map((f) => `<details class="faq"><summary>${f[0]}</summary><div class="a">${f[1]}</div></details>`).join('')}</div></section>
    <section class="card c12" style="grid-column:1/-1"><div class="callout crit">${ic('alert')}<div><b>Emergency</b>If someone has sudden confusion, severe headache or trouble speaking, call 112 immediately. This app is not for emergencies.</div></div></section></div>`;
}

function sw(k, label, desc) { return `<div class="setrow"><div class="tx"><b>${label}</b><span>${desc}</span></div><button class="sw" role="switch" aria-checked="${!!S.settings[k]}" data-act="switch" data-arg="${k}" aria-label="${label}"></button></div>`; }
function viewSettings() {
  const large = document.documentElement.classList.contains('large'), p = S.profile, h = S.health;
  const caps = h ? h.capabilities : null;
  const row = (ok, label, detail) => `<div class="setrow"><div class="tx"><b>${label}</b><span>${esc(detail)}</span></div>${chip(ok ? 't-ok' : 't-crit', ok ? 'Ready' : 'Problem')}</div>`;
  return head('Settings', 'Profile, text size, language and data.') + `<div class="grid">
  <section class="card c6"><h2>Profile</h2><div class="setrow" style="margin-top:8px"><div class="tx"><b>${p ? esc(p.name) : 'No profile yet'}</b><span>${p ? (p.age ? 'Age ' + esc(p.age) : 'Age not set') : 'Add the name and age of the person being screened.'}</span></div><button class="btn sm" data-act="profile">${p ? 'Edit' : 'Set up'}</button></div></section>
  <section class="card c6"><h2>Display</h2><div class="setrow" style="margin-top:8px"><div class="tx"><b>Text size</b><span>Larger text is easier to read.</span></div><div class="seg" role="group" aria-label="Text size"><button data-act="size" data-arg="n" aria-pressed="${!large}">Normal</button><button data-act="size" data-arg="l" aria-pressed="${large}">Large</button></div></div></section>
  <section class="card c6"><h2>Check-in language and sound</h2><div class="setrow" style="margin-top:8px"><div class="tx"><b>${esc(t('lang_label'))}</b><span>Instructions during the check-in, written and spoken.</span></div><div class="seg" role="group" aria-label="Language"><button data-act="lang" data-arg="en" aria-pressed="${Lang.get() === 'en'}">English</button><button data-act="lang" data-arg="ml" aria-pressed="${Lang.get() === 'ml'}">മലയാളം</button></div></div>
    <div class="setrow"><div class="tx"><b>Spoken instructions</b><span>Read aloud by this device’s voice, or by recordings if you add them.</span></div><button class="sw" role="switch" aria-checked="${Say.enabled()}" data-act="audio-toggle" aria-label="Spoken instructions"></button></div>
    <div class="row" style="margin-top:10px"><button class="btn sm" data-act="voice-test">${ic('mic')}Test the voice</button></div>
    ${Say.mlMissing() && Say.enabled() ? `<div class="callout warn" style="margin-top:10px">${ic('info')}<div>${esc(t('no_ml_voice'))}</div></div>` : ''}</section>
  <section class="card c6"><h2>Data on this device</h2><p class="sub">Past results are kept in this browser only. They are not sent anywhere.</p><div class="row" style="margin-top:12px"><button class="btn" data-act="clear-history">Clear history</button></div></section>
  <section class="card c6"><h2>Server status</h2>${caps ? row(true, 'Server', 'Version ' + h.version) + row(caps.mediapipe.solutions_api, 'Eye tracking (MediaPipe)', caps.mediapipe.solutions_api ? 'Version ' + (caps.mediapipe.version || '') : (caps.mediapipe.detail || 'Not available')) + row(caps.librosa.installed, 'Voice analysis (librosa)', caps.librosa.installed ? 'Installed' : 'Run: pip install -r requirements.txt') + `<div class="setrow"><div class="tx"><b>Picture-quality gate</b><span>${h.quality_gate === false ? 'Off: poor pictures are still counted' : 'On: poor pictures are not counted'}</span></div></div>` : `<p class="sub">Could not reach the server.</p>`}<button class="btn sm" style="margin-top:12px" data-act="refresh-health">Check again</button></section></div>`;
}
