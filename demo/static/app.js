/* ==========================================================================
   AXIOM workspace — vanilla JS, no dependencies.
   Rules this file follows:
   - Every value shown comes from /api/evidence, /api/context or /api/state.
   - Data is inserted with textContent only; no report text becomes HTML.
   - Pipeline stages are derived from the real run output; nothing is
     animated to completion on its own.
   - Missing values are shown as missing, never as zero.
   ========================================================================== */
'use strict';

const TOKEN = document.querySelector('meta[name="axiom-token"]').content;
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const store = {
  reports: [],
  context: null,
  state: { status: 'idle', output: '' },
  prevStatus: null,
  approvalSent: false,
  reviewKey: null,
  selected: null,
  filter: 'all',
  query: '',
  wsPanel: 'overview',
  evidenceLoaded: false,
};

/* ---------------------------------------------------------- DOM helpers */

function h(tag, props, ...children) {
  const el = document.createElement(tag);
  if (props) {
    for (const [key, value] of Object.entries(props)) {
      if (value === undefined || value === null || value === false) continue;
      if (key === 'class') el.className = value;
      else if (key === 'text') el.textContent = value;
      else if (key === 'vars') for (const [k, v] of Object.entries(value)) el.style.setProperty(k, v);
      else if (key.startsWith('on')) el.addEventListener(key.slice(2), value);
      else el.setAttribute(key, value === true ? '' : value);
    }
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

const missing = (label = 'Not recorded') => h('span', { class: 'missing', text: label });

function fact(label, value) {
  const dd = h('dd');
  if (value instanceof Node) dd.append(value);
  else if (value === undefined || value === null || value === '') dd.append(missing());
  else dd.textContent = String(value);
  return h('div', null, h('dt', { text: label }), dd);
}

/* ---------------------------------------------------------- formatting */

const isNum = (v) => typeof v === 'number' && Number.isFinite(v);
const fixed = (v, d) => (isNum(v) ? v.toFixed(d) : null);
function seconds(v) {
  if (!isNum(v)) return null;
  return v < 1 ? `${Math.round(v * 1000)} ms` : `${v.toFixed(2)} s`;
}
const ms = (v) => (isNum(v) ? (v >= 1000 ? `${(v / 1000).toFixed(2)} s` : `${v.toFixed(v < 20 ? 1 : 0)} ms`) : null);
const shortHash = (hash) => (typeof hash === 'string' && hash.length > 20 ? `${hash.slice(0, 10)}…${hash.slice(-6)}` : hash || null);
function date(iso) {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'UTC' }) + ' UTC';
}
function dayOnly(iso) {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
}
const STATUS_LABEL = {
  verified: 'Verified',
  verification_failed: 'Verification failed',
  proposal_validated: 'Proposal validated',
  candidate_recovered: 'Candidate recovered',
  failed: 'Failed',
  attempt_limit_reached: 'Attempt limit reached',
  preparation_rejected: 'Preparation rejected',
  execution_error: 'Execution error',
};
const humanStatus = (s) => STATUS_LABEL[s] || (s ? s.replaceAll('_', ' ') : null);

/* ---------------------------------------------------------- API */

async function api(path, options = {}) {
  const response = await fetch(path, { cache: 'no-store', ...options });
  if (!response.ok) {
    const message = (await response.text().catch(() => '')) || response.statusText;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  const type = response.headers.get('Content-Type') || '';
  return type.includes('application/json') ? response.json() : response.text();
}

const postAction = (name) => api(`/api/${name}`, { method: 'POST', headers: { 'X-Axiom-Token': TOKEN } });

function alertBar(message) {
  const bar = $('#global-alert');
  if (!message) { bar.hidden = true; bar.textContent = ''; return; }
  bar.textContent = message;
  bar.hidden = false;
}

/* ---------------------------------------------------------- evidence model */

function byTime(a, b) {
  return String(a.timestamp_utc || '').localeCompare(String(b.timestamp_utc || '')) || String(a._filename).localeCompare(String(b._filename));
}
function latest(id) {
  const matches = store.reports.filter((r) => r.experiment_id === id).sort(byTime);
  return matches.length ? matches[matches.length - 1] : null;
}

function kinds(r) {
  const k = new Set();
  const mode = String(r.mode || '');
  const ds = String(r.dataset_type || '');
  if (mode.includes('offline') || ds.includes('replay')) k.add('offline');
  if (!k.has('offline') && (r.generation_model || r.model || r.embedding_model || r.retrieval_metrics)) k.add('live');
  if (r.candidates || r.baseline || r.repaired) k.add('verification');
  return k;
}

const POSITIVE = new Set(['verified', 'proposal_validated', 'candidate_recovered']);
const NEGATIVE = new Set(['failed', 'attempt_limit_reached', 'preparation_rejected', 'execution_error', 'verification_failed']);

function outcome(r) {
  if (r.status) {
    if (POSITIVE.has(r.status)) return { cls: 'pos', label: humanStatus(r.status) };
    if (NEGATIVE.has(r.status)) return { cls: 'neg', label: humanStatus(r.status) };
    return { cls: '', label: humanStatus(r.status) };
  }
  if (Array.isArray(r.candidates)) {
    const by = Object.fromEntries(r.candidates.map((c) => [c.candidate, c]));
    const asDesigned = by.original_defect && !by.original_defect.accepted && by.hardcoded_repair && !by.hardcoded_repair.accepted && by.general_repair && by.general_repair.accepted;
    return asDesigned ? { cls: 'pos', label: 'Controls behaved as designed' } : { cls: 'neg', label: 'Controls did not behave as designed' };
  }
  if (Array.isArray(r.semantic_ranking) && r.expected_relevant_document) {
    const top = r.semantic_ranking[0] && r.semantic_ranking[0].document_id;
    return top === r.expected_relevant_document ? { cls: 'pos', label: 'Expected document ranked first' } : { cls: 'neg', label: 'Expected document not ranked first' };
  }
  return { cls: '', label: 'Recorded' };
}

const WHAT = {
  synthetic_smoke_test: 'SIE smoke test',
  synthetic_controlled_experiment: 'Negative-control verification',
  synthetic_live_response_replay: 'Replay of a live proposal through patch preparation',
  synthetic_integrated_live_repair: 'Integrated live repair',
  synthetic_evidence_addressed_repair: 'Evidence-addressed live repair',
  synthetic_retrieval_guided_direct_repair: 'Retrieval-guided direct repair',
  synthetic_controlled_repair: 'Offline replay with isolated verification',
};
function describe(r) {
  if (r.mode === 'offline_model_output_recovery') return 'Offline recovery of recorded model output';
  if (r.experiment_id === 'EXP-002') return 'SIE retrieval and reranking smoke test';
  if (r.experiment_id === 'EXP-003') return 'Live repair generation';
  return WHAT[r.dataset_type] || humanStatus(r.dataset_type) || 'Experiment report';
}

function failureReason(r) {
  if (r.error_type || r.reason || r.error) return [r.error_type, r.reason || r.error].filter(Boolean).join(': ');
  if (Array.isArray(r.attempts) && r.attempts.length) {
    const reasons = [...new Set(r.attempts.map((a) => a.reason).filter(Boolean))];
    if (reasons.length) return reasons.join(' · ');
  }
  return null;
}

function models(r) {
  const list = [r.embedding_model, r.reranker_model, r.generation_model, r.model].filter(Boolean);
  for (const m of r.retrieval_metrics || []) if (m.model) list.push(m.model);
  return [...new Set(list)];
}

function inferenceRows(r) {
  const rows = [];
  for (const m of [...(r.metrics || []), ...(r.retrieval_metrics || [])]) {
    rows.push({ op: m.operation, model: m.model, elapsed: m.elapsed_seconds, items: m.item_count });
  }
  for (const g of [...(r.generation_metrics || []), ...(r.generation || [])]) {
    if (!g || typeof g !== 'object' || !('elapsed_seconds' in g || 'usage' in g)) continue;
    rows.push({ op: 'generate', model: g.model, elapsed: g.elapsed_seconds, ttft: g.ttft_ms, tpot: g.tpot_ms, usage: g.usage, finish: g.finish_reason });
  }
  return rows;
}

function verificationRows(r) {
  const rows = [];
  const add = (name, c) => {
    if (!c) return;
    for (const [check, res] of [['Regression', c.regression], ['Independent', c.independent]]) {
      if (res) rows.push({ name, check, ...res, accepted: c.accepted });
    }
  };
  if (r.baseline) add('Original defect', r.baseline);
  if (r.repaired) add('Model-generated repair', r.repaired);
  for (const c of r.candidates || []) add(candidateName(c.candidate), c);
  return rows;
}
const candidateName = (id) => ({ original_defect: 'Original defect', hardcoded_repair: 'Hardcoded repair', general_repair: 'General repair' }[id] || humanStatus(id));

/* ---------------------------------------------------------- python highlighting */

const PY = /(#.*$)|(f?"(?:[^"\\]|\\.)*"|f?'(?:[^'\\]|\\.)*')|\b(def|return|for|in|if|elif|else|while|import|from|class|not|and|or|is|None|True|False|lambda|with|as|try|except|raise|pass|yield)\b|\b(\d+(?:\.\d+)?)\b|\b(sum|len|sorted|print|range|min|max)\b/g;

function highlight(text) {
  const frag = document.createDocumentFragment();
  let last = 0;
  let afterDef = false;
  text.replace(PY, (match, com, str, kw, num, bi, offset) => {
    if (offset > last) {
      const plain = text.slice(last, offset);
      if (afterDef) {
        const m = plain.match(/^(\s*)([A-Za-z_]\w*)(.*)$/s);
        if (m) {
          frag.append(m[1], h('span', { class: 'tok-fn', text: m[2] }), m[3]);
        } else frag.append(plain);
        afterDef = false;
      } else frag.append(plain);
    }
    const cls = com ? 'tok-com' : str ? 'tok-str' : kw ? 'tok-kw' : num ? 'tok-num' : 'tok-bi';
    frag.append(h('span', { class: cls, text: match }));
    if (kw === 'def' || kw === 'class') afterDef = true;
    last = offset + match.length;
    return match;
  });
  if (last < text.length) {
    const rest = text.slice(last);
    const m = afterDef && rest.match(/^(\s*)([A-Za-z_]\w*)(.*)$/s);
    if (m) frag.append(m[1], h('span', { class: 'tok-fn', text: m[2] }), m[3]);
    else frag.append(rest);
  }
  return frag;
}

function codeView(title, text, startLine = 1, defectText = null) {
  const lines = String(text || '').replace(/\r\n?/g, '\n').replace(/\n+$/, '').split('\n');
  const body = h('div', { class: 'code-lines', role: 'presentation' });
  lines.forEach((line, i) => {
    const isDefect = defectText && line.trim() === defectText.trim();
    body.append(h('div', { class: `code-line${isDefect ? ' is-defect' : ''}` },
      h('span', { class: 'ln', text: String(startLine + i) }),
      h('span', null, highlight(line)),
    ));
  });
  return h('div', { class: 'code-view' }, title ? h('div', { class: 'code-head' }, title) : null, body);
}

/* ---------------------------------------------------------- unified diff */

function parseDiff(text) {
  const lines = String(text || '').replace(/\r\n?/g, '\n').split('\n');
  const files = { from: '', to: '' };
  const rows = [];
  let o = 0;
  let n = 0;
  let dels = [];
  let adds = [];
  let added = 0;
  let removed = 0;
  const flush = () => {
    const count = Math.max(dels.length, adds.length);
    for (let i = 0; i < count; i += 1) rows.push({ type: 'change', left: dels[i] || null, right: adds[i] || null });
    dels = [];
    adds = [];
  };
  for (const line of lines) {
    if (line === '' || line.startsWith('\\')) continue;
    if (line.startsWith('--- ')) { files.from = line.slice(4).trim(); continue; }
    if (line.startsWith('+++ ')) { files.to = line.slice(4).trim(); continue; }
    if (line.startsWith('@@')) {
      flush();
      const m = line.match(/@@ -(\d+)(?:,\d+)? \+(\d+)/);
      if (m) { o = Number(m[1]); n = Number(m[2]); }
      continue;
    }
    if (line.startsWith('-')) { dels.push({ n: o, t: line.slice(1) }); o += 1; removed += 1; continue; }
    if (line.startsWith('+')) { adds.push({ n: n, t: line.slice(1) }); n += 1; added += 1; continue; }
    flush();
    const t = line.startsWith(' ') ? line.slice(1) : line;
    rows.push({ type: 'ctx', left: { n: o, t }, right: { n: n, t } });
    o += 1;
    n += 1;
  }
  flush();
  return { files, rows, added, removed };
}

function diffView(diffText) {
  const parsed = parseDiff(diffText);
  const side = (which, title) => {
    const col = h('div', { class: 'diff-side' }, h('div', { class: 'diff-title' }, h('code', { text: title })));
    for (const row of parsed.rows) {
      const cell = row[which];
      const cls = !cell ? 'empty' : row.type === 'change' ? (which === 'left' ? 'del' : 'add') : 'ctx';
      col.append(h('div', { class: `diff-row ${cls}` },
        h('span', { class: 'ln', text: cell ? String(cell.n) : '' }),
        h('span', { class: 'tx' }, cell ? highlight(cell.t) : ''),
      ));
    }
    return col;
  };
  return {
    parsed,
    el: h('div', { class: 'diff', role: 'group', 'aria-label': `Side-by-side diff: ${parsed.removed} line removed, ${parsed.added} line added` },
      side('left', parsed.files.from || 'original'),
      side('right', parsed.files.to || 'candidate')),
  };
}

async function copyText(text, button) {
  const original = button.textContent;
  try {
    if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(text);
    else {
      const area = h('textarea', { class: 'visually-hidden', 'aria-hidden': 'true' });
      area.value = text;
      document.body.append(area);
      area.select();
      document.execCommand('copy');
      area.remove();
    }
    button.textContent = 'Copied';
  } catch {
    button.textContent = 'Copy failed';
  }
  setTimeout(() => { button.textContent = original; }, 1600);
}

/* ---------------------------------------------------------- live run model */

const STAGES = [
  ['investigate', 'Investigate'],
  ['retrieve', 'Retrieve'],
  ['propose', 'Propose'],
  ['authorize', 'Authorize'],
  ['verify', 'Verify'],
  ['export', 'Export'],
];
const STATE_TEXT = {
  idle: 'Not started',
  running: 'Running',
  awaiting: 'Awaiting authorization',
  passed: 'Passed',
  failed: 'Failed',
  rejected: 'Rejected',
};

function normalise(output) {
  return String(output || '').replace(/\r\n?/g, '\n');
}

function parseReview(output) {
  const out = normalise(output);
  const start = out.indexOf('=== AXIOM REPAIR REVIEW ===');
  if (start < 0) return null;
  const after = out.slice(start + '=== AXIOM REPAIR REVIEW ==='.length);
  const end = after.indexOf('Contract fingerprint:');
  const contract = (out.match(/Contract fingerprint:\s*([0-9a-f]{64})/) || [])[1] || null;
  const approval = (out.match(/Approval ID:\s*([0-9a-f]{64})/) || [])[1] || null;
  return { diff: (end >= 0 ? after.slice(0, end) : after).trim(), contract, approval };
}

function parseFinal(output) {
  const out = normalise(output);
  const marker = '=== FINAL EXP-010 REPORT ===';
  const start = out.indexOf(marker);
  if (start < 0) return null;
  let body = out.slice(start + marker.length);
  const saved = body.indexOf('Evidence saved:');
  if (saved >= 0) body = body.slice(0, saved);
  try { return JSON.parse(body.trim()); } catch { return null; }
}

function derive(state) {
  const out = normalise(state.output);
  const st = state.status;
  const s = Object.fromEntries(STAGES.map(([k]) => [k, 'idle']));
  const has = (m) => out.includes(m);
  const active = st === 'running' || st === 'awaiting_approval';
  const result = { stages: s, phase: 'idle', review: null, report: null, started: Boolean(out) || active };
  if (!result.started) return result;

  const recovered = has('Original SOURCE constant recovered.');
  const confirmed = has('Original source fingerprint confirmed.');
  const review = has('=== AXIOM REPAIR REVIEW ===');
  const denied = has('Verification denied. No candidate executed.');
  const verifying = has('=== VERIFYING ORIGINAL DEFECT ===');
  const final = has('=== FINAL EXP-010 REPORT ===');
  const saved = has('Evidence saved:');
  result.review = review ? parseReview(out) : null;
  result.report = final ? parseFinal(out) : null;

  s.investigate = recovered ? 'passed' : active ? 'running' : 'failed';
  if (recovered) s.retrieve = confirmed ? 'passed' : active ? 'running' : 'failed';
  if (confirmed) s.propose = review ? 'passed' : active ? 'running' : 'failed';
  if (review) {
    if (denied) s.authorize = 'rejected';
    else if (st === 'awaiting_approval') s.authorize = 'awaiting';
    else if (verifying || final || store.approvalSent) s.authorize = 'passed';
    else s.authorize = active ? 'running' : 'failed';
  }
  if (s.authorize === 'passed') {
    if (final) s.verify = result.report && result.report.status === 'verified' ? 'passed' : 'failed';
    else s.verify = active ? 'running' : 'failed';
  }
  if (final) s.export = saved ? 'passed' : active ? 'running' : 'failed';

  if (denied) result.phase = 'rejected';
  else if (st === 'awaiting_approval') result.phase = 'awaiting';
  else if (active) result.phase = verifying ? 'verifying' : 'replaying';
  else if (st === 'completed') result.phase = 'completed';
  else if (st === 'failed') result.phase = 'failed';
  return result;
}

function currentStage(d) {
  const order = STAGES.map(([k]) => k);
  const flagged = order.find((k) => ['running', 'awaiting', 'failed', 'rejected'].includes(d.stages[k]));
  if (flagged) return flagged;
  const passed = order.filter((k) => d.stages[k] === 'passed');
  return passed.length ? passed[passed.length - 1] : null;
}

/* ---------------------------------------------------------- pipeline UI */

function renderPipeline() {
  const d = derive(store.state);
  const list = $('#pipeline');
  list.replaceChildren(...STAGES.map(([key, name], i) => {
    const state = d.stages[key];
    return h('li', { class: 'stage', 'data-state': state, 'aria-current': currentStage(d) === key ? 'step' : null },
      h('div', { class: 'stage-node' }, h('span', { class: 'stage-dot', 'aria-hidden': 'true', text: state === 'passed' ? '✓' : state === 'failed' || state === 'rejected' ? '×' : String(i + 1) })),
      h('span', { class: 'stage-name', text: name }),
      h('span', { class: 'stage-state', text: STATE_TEXT[state] }),
    );
  }));

  const status = $('#pipeline-status');
  const recorded = latest('EXP-010');
  status.classList.toggle('is-replay', d.phase === 'replaying');
  const messages = {
    idle: recorded
      ? `No run in this session. The last recorded run was ${humanStatus(recorded.status).toLowerCase()} on ${dayOnly(recorded.timestamp_utc)}.`
      : 'No run in this session.',
    replaying: 'Replaying model output recorded during EXP-008. No model is being called.',
    awaiting: 'Paused. Review the proposed repair and decide whether it may execute.',
    verifying: 'Approved. Running isolated verification in Docker.',
    completed: d.report && d.report.status === 'verified'
      ? 'Verification passed. A new EXP-010 report was written to results/raw.'
      : 'The run finished. See the execution history for the full output.',
    rejected: 'You rejected the proposal. No candidate code executed.',
    failed: (() => {
      const stage = currentStage(d);
      if (d.report && d.report.status === 'verification_failed') return 'Verification did not pass. The report was saved; see the verification lab and execution history.';
      return stage ? `The run stopped at ${STAGES.find(([k]) => k === stage)[1]}. See the execution history for the output.` : 'The run stopped. See the execution history for the output.';
    })(),
  };
  status.textContent = messages[d.phase];

  const busy = store.state.status === 'running' || store.state.status === 'awaiting_approval';
  $('#run-btn').disabled = busy;
  $('#run-btn').textContent = busy ? 'Run in progress' : d.started ? 'Run again' : 'Run offline verification';
  $('#mode-badge').hidden = !d.started;
  return d;
}

/* ---------------------------------------------------------- authorization dialog */

let lastFocus = null;

function renderAuth(d) {
  const overlay = $('#auth-overlay');
  const show = store.state.status === 'awaiting_approval' && d.review;
  if (!show) {
    if (!overlay.hidden) {
      overlay.hidden = true;
      if (lastFocus && document.contains(lastFocus)) lastFocus.focus();
    }
    return;
  }
  const key = `${d.review.approval}|${d.review.contract}`;
  if (store.reviewKey !== key) {
    store.reviewKey = key;
    const view = diffView(d.review.diff);
    $('#auth-diff').replaceChildren(
      h('div', { class: 'diff-toolbar' },
        h('span', { class: 'diff-meta', text: `${view.parsed.removed} line removed, ${view.parsed.added} line added` }),
        h('button', { class: 'btn btn-quiet btn-sm', type: 'button', onclick: (e) => copyText(d.review.diff, e.currentTarget) }, 'Copy patch'),
      ),
      view.el,
    );
    $('#auth-approval').textContent = d.review.approval || 'Not shown in output';
    $('#auth-contract').textContent = d.review.contract || 'Not shown in output';
    $('#auth-confirm').checked = false;
    $('#approve-btn').disabled = true;
  }
  if (overlay.hidden) {
    lastFocus = document.activeElement;
    overlay.hidden = false;
    $('#auth-confirm').focus({ preventScroll: true });
    $('.auth-body').scrollTop = 0;
  }
}

function trapFocus(event) {
  const overlay = $('#auth-overlay');
  if (overlay.hidden) return;
  if (event.key === 'Escape') {
    event.preventDefault();
    $('#auth-confirm').focus();
    return;
  }
  if (event.key !== 'Tab') return;
  const focusable = $$('button, input, a[href], [tabindex]:not([tabindex="-1"])', overlay).filter((el) => !el.disabled && el.offsetParent !== null);
  if (!focusable.length) return;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
  else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
}

/* ---------------------------------------------------------- overview */

function setBind(key, value, cls) {
  for (const node of $$(`[data-bind="${key}"]`)) {
    if (value !== null && value !== undefined) node.textContent = value;
    if (cls) node.setAttribute('class', cls);
  }
}

function renderPlate() {
  const src = latest('EXP-008');
  const ver = latest('EXP-010');
  const e1 = src && (src.retrieved_evidence || []).find((e) => e.reranker_rank === 0);
  if (e1) {
    setBind('plate.file', `${e1.path} · lines ${e1.start_line}–${e1.end_line}`);
    setBind('plate.rerank', fixed(e1.reranker_score, 4));
    setBind('plate.semantic', fixed(e1.semantic_similarity, 3));
  }
  if (ver) {
    setBind('plate.model', ver.generation_model);
    setBind('plate.approval', shortHash(ver.approval_id));
    setBind('plate.case', ver.case_id);
    const cell = (c, key) => {
      const r = c && c[key];
      if (!r) return [null, null];
      return [`exit ${r.returncode}${r.passed ? '  pass' : '  fail'}`, r.passed ? 'plate-pass' : 'plate-fail'];
    };
    for (const [bind, cand, key] of [['plate.b.reg', ver.baseline, 'regression'], ['plate.b.ind', ver.baseline, 'independent'], ['plate.r.reg', ver.repaired, 'regression'], ['plate.r.ind', ver.repaired, 'independent']]) {
      const [text, cls] = cell(cand, key);
      setBind(bind, text, cls);
    }
    setBind('plate.verdict', ver.status === 'verified' ? 'Verified' : humanStatus(ver.status), ver.status === 'verified' ? 'plate-verdict' : 'plate-fail');
  }
  const files = [src && src.experiment_id, latest('EXP-009') && 'EXP-009', ver && ver.experiment_id].filter(Boolean);
  if (files.length) setBind('plate.sources', files.join(', ').replace(/, ([^,]*)$/, ' and $1'));
}

function stripItem(value, label, source) {
  const v = value === null || value === undefined;
  return h('div', { class: 'strip-item' },
    h('span', { class: `strip-value${v ? ' is-missing' : ''}`, text: v ? 'Not recorded' : value }),
    h('span', { class: 'strip-label', text: label }),
    source ? h('span', { class: 'strip-source', text: source }) : null,
  );
}

function renderStrip() {
  const ver = latest('EXP-010');
  const src = latest('EXP-008');
  const tests = store.context && store.context.test_execution;
  const items = [];
  if (ver) {
    items.push(stripItem(ver.status === 'verified' ? 'Verified' : humanStatus(ver.status), 'Model-generated repair accepted by both checks', ver._filename));
    const count = (c) => (c ? [c.regression, c.independent].filter((x) => x && x.passed).length : null);
    const r = count(ver.repaired);
    const b = count(ver.baseline);
    items.push(stripItem(r === null ? null : `${r} of 2`, `Checks the repair passed; the original passed ${b === null ? 'an unrecorded number' : `${b} of 2`}`, ver._filename));
    items.push(stripItem(isNum(ver.new_inference_calls) ? String(ver.new_inference_calls) : null, 'New inference calls during offline replay', ver._filename));
  }
  if (src) {
    const ev = [...(src.retrieved_evidence || [])].sort((a, b) => a.reranker_rank - b.reranker_rank);
    if (ev.length > 1) items.push(stripItem(fixed(ev[0].reranker_score, 4), `Reranker score for ${ev[0].symbol}; the next function scored ${fixed(ev[1].reranker_score, 3)}`, src._filename));
  }
  items.push(stripItem(tests && isNum(tests.passed) ? `${tests.passed} of ${tests.total_parsed}` : null, tests ? `Automated tests passed in the recorded run of ${dayOnly(tests.timestamp_utc)}` : 'Automated test record not found', tests ? 'test_execution.json' : null));
  $('#evidence-strip').replaceChildren(...items);
}

function renderControls(target) {
  const control = latest('EXP-004');
  if (!control || !Array.isArray(control.candidates)) {
    target.replaceChildren(h('p', { class: 'body-copy', text: 'The EXP-004 negative-control report was not found.' }));
    return;
  }
  const pill = (res) => (res ? h('span', { class: `verdict ${res.passed ? 'pass' : 'fail'}` }, res.passed ? 'Pass' : 'Fail', h('small', { text: `exit ${res.returncode}` })) : missing());
  const rows = control.candidates.map((c) => h('div', { class: `cc-row${c.candidate === 'hardcoded_repair' ? ' is-highlight' : ''}` },
    h('div', { class: 'cc-name' }, candidateName(c.candidate), h('small', { text: c.candidate === 'hardcoded_repair' ? 'Passes the existing tests, fails independent behaviour' : humanStatus(c.candidate_origin) })),
    h('div', null, pill(c.regression)),
    h('div', null, pill(c.independent)),
    h('div', null, h('span', { class: `verdict ${c.accepted ? 'pass' : 'fail'}`, text: c.accepted ? 'Accepted' : 'Rejected' })),
  ));
  target.replaceChildren(
    h('div', { class: 'cc-row cc-head' }, h('div', { text: `Candidate · ${control.case_id || control.candidates[0].case_id}` }), h('div', { text: 'Regression check' }), h('div', { text: 'Independent check' }), h('div', { text: 'AXIOM verdict' })),
    ...rows,
  );
}

function renderModels() {
  const src = latest('EXP-008');
  const smoke = latest('EXP-002');
  const metric = (op, model) => (src && (src.retrieval_metrics || []).filter((m) => m.operation === op && m.model === model)) || [];
  const gen = src && (src.generation_metrics || [])[0];
  const enc = metric('encode', 'BAAI/bge-m3');
  const rr = metric('rerank', 'Qwen/Qwen3-Reranker-0.6B')[0];
  const measure = (pairs) => h('div', { class: 'model-measure' }, pairs.filter(([, v]) => v !== null && v !== undefined).map(([label, v]) => h('span', null, `${label} `, h('b', { text: v }))));

  const roles = [
    {
      id: 'BAAI/bge-m3',
      job: 'Find the evidence worth reading',
      why: 'Dense embeddings compare the issue with every function in the repository, so the defect reaches the candidate set even when the issue and the code use different words.',
      m: [['corpus encode', enc[0] ? `${seconds(enc[0].elapsed_seconds)} · ${enc[0].item_count} functions` : null], ['query encode', enc[1] ? seconds(enc[1].elapsed_seconds) : null], ['dimensions', smoke && smoke.embedding_dimension ? String(smoke.embedding_dimension) : null]],
    },
    {
      id: 'Qwen/Qwen3-Reranker-0.6B',
      job: 'Rank it with precision',
      why: 'A reranker reads the issue and each candidate together, so it can separate the real defect from functions that only look similar.',
      m: [['rerank', rr ? `${seconds(rr.elapsed_seconds)} · ${rr.item_count} candidates` : null]],
    },
    {
      id: (src && src.generation_model) || 'Qwen/Qwen3.5-4B',
      job: 'Propose a bounded repair',
      why: 'A small generator writes a single-function change grounded in evidence IDs. Its output is parsed strictly and never runs without approval.',
      m: gen ? [['generation', seconds(gen.elapsed_seconds)], ['first token', ms(gen.ttft_ms)], ['per token', ms(gen.tpot_ms)], ['tokens', gen.usage ? String(gen.usage.total_tokens) : null], ['SIE credits', gen.usage && isNum(gen.usage.credits_charged) ? String(gen.usage.credits_charged) : null]] : [],
    },
  ];
  $('#model-roles').replaceChildren(...roles.map((r) => h('div', { class: 'model-role' },
    h('span', { class: 'model-id', text: r.id }),
    h('span', { class: 'model-job', text: r.job }),
    h('p', { class: 'model-why', text: r.why }),
    measure(r.m),
  )));

  const ev = src ? [...(src.retrieved_evidence || [])] : [];
  const chart = $('#score-chart');
  if (ev.length < 2) {
    $('#sie-insight').textContent = 'The EXP-008 retrieval report was not found.';
    chart.replaceChildren(missing('Retrieval scores not recorded'));
    return;
  }
  const bySem = [...ev].sort((a, b) => b.semantic_similarity - a.semantic_similarity);
  const byRr = [...ev].sort((a, b) => a.reranker_rank - b.reranker_rank);
  const semGap = bySem[0].semantic_similarity - bySem[1].semantic_similarity;
  const rrGap = byRr[0].reranker_score - byRr[1].reranker_score;
  const lastRr = byRr[byRr.length - 1];
  const semPos = bySem.indexOf(lastRr) + 1;
  $('#sie-insight').textContent =
    `In EXP-008, bge-m3 put ${bySem[0].symbol} first with cosine similarity ${fixed(bySem[0].semantic_similarity, 3)}, only ${fixed(semGap, 3)} ahead of ${bySem[1].symbol}. ` +
    `The reranker widened that margin to ${fixed(rrGap, 3)} (${fixed(byRr[0].reranker_score, 4)} against ${fixed(byRr[1].reranker_score, 3)}) and moved ${lastRr.symbol} from position ${semPos} by similarity to last, with a score of ${fixed(lastRr.reranker_score, 3)}. ` +
    'Embeddings decide what is worth reading; the reranker decides what matters.';

  chart.replaceChildren(
    h('div', { class: 'score-legend' }, h('span', null, h('i', { class: 'k-sem' }), 'bge-m3 cosine similarity'), h('span', null, h('i', { class: 'k-rr' }), 'Reranker score')),
    ...byRr.map((e) => h('div', { class: 'score-row' },
      h('span', { class: 'score-name' }, e.symbol, h('small', { text: `${e.id} · lines ${e.start_line}–${e.end_line}` })),
      h('div', { class: 'score-bars' },
        h('div', { class: 'bar bar-sem', vars: { '--w': `${Math.max(0, Math.min(1, e.semantic_similarity)) * 100}%` } }, h('span'), h('em', { text: fixed(e.semantic_similarity, 3) })),
        h('div', { class: 'bar bar-rr', vars: { '--w': `${Math.max(0, Math.min(1, e.reranker_score)) * 100}%` } }, h('span'), h('em', { text: fixed(e.reranker_score, 4) })),
      ),
    )),
  );
}

function renderLedger() {
  const groups = new Map();
  for (const r of [...store.reports].sort(byTime)) {
    const id = r.experiment_id || r._filename;
    if (!groups.has(id)) groups.set(id, []);
    groups.get(id).push(r);
  }
  const items = [];
  for (const [id, runs] of groups) {
    const counts = new Map();
    for (const r of runs) {
      const o = outcome(r);
      counts.set(o.label, { n: ((counts.get(o.label) || {}).n || 0) + 1, cls: o.cls });
    }
    const reason = runs.map(failureReason).find(Boolean);
    items.push(h('li', null,
      h('span', { class: 'ledger-id', text: id }),
      h('span', { class: 'ledger-what' }, describe(runs[runs.length - 1]), reason ? h('small', { text: reason.length > 140 ? `${reason.slice(0, 137)}…` : reason }) : null),
      h('span', null, ...[...counts].map(([label, c], i) => h('span', null, i ? ', ' : '', h('span', { class: `verdict ${c.cls === 'pos' ? 'pass' : c.cls === 'neg' ? 'fail' : 'muted'}` }, runs.length > 1 ? `${c.n} × ${label}` : label)))),
    ));
  }
  $('#run-ledger').replaceChildren(...items);
}

function renderOverview() {
  renderPlate();
  renderStrip();
  renderControls($('#overview-controls'));
  renderModels();
  renderLedger();
}

/* ---------------------------------------------------------- workspace panels */

const PANELS = {
  overview: { title: 'Repair verification', sub: 'Replay the recorded repair, review it, then authorise isolated verification.' },
  investigation: { title: 'Defect investigation', sub: 'The reported issue and the code AXIOM identified as responsible.' },
  retrieval: { title: 'Evidence retrieval', sub: 'How Superlinked SIE found and ranked the evidence for this defect.' },
  repair: { title: 'Repair review', sub: 'The candidate repair, exactly as recovered from recorded model output.' },
  verification: { title: 'Verification lab', sub: 'Why AXIOM trusts this repair, and why green tests alone would not be enough.' },
  history: { title: 'Execution history', sub: 'Output of runs started from this workspace, and earlier recorded verification runs.' },
  archive: { title: 'Experiment archive', sub: 'Every recorded experiment, including the ones that failed.' },
};

function issueQuote(src) {
  return h('blockquote', { class: 'quote' }, src.issue || 'No issue recorded.', h('cite', { text: `${src.case_id || ''} · ${src._filename}` }));
}

function panelOverview(el) {
  const src = latest('EXP-008');
  const ver = latest('EXP-010');
  if (!src && !ver) { el.replaceChildren(h('p', { class: 'empty', text: 'No case evidence was found in results/raw.' })); return; }
  const steps = [
    ['Investigate', 'Check the SHA-256 of the original EXP-008 report and the recovered candidate, and recover the original source.'],
    ['Retrieve', 'Confirm the original source fingerprint and locate the evidence chunk SIE retrieved during the live run.'],
    ['Propose', 'Apply the recovered Qwen3.5-4B function to the source and show the exact diff.'],
    ['Authorize', 'Pause until you approve or reject the change.'],
    ['Verify', 'Run the original and the repair through the regression and independent checks in Docker.'],
    ['Export', 'Write a new EXP-010 report with exit codes, durations and fingerprints.'],
  ];
  el.replaceChildren(
    h('div', { class: 'block' },
      h('dl', { class: 'facts' },
        fact('Case', (ver || src).case_id),
        fact('File under repair', src && src.allowed_file),
        fact('Functions indexed', src ? String((src.retrieved_evidence || []).length) : null),
        fact('Repair model', (ver || src).generation_model),
        fact('Last recorded verdict', ver ? `${humanStatus(ver.status)}, ${dayOnly(ver.timestamp_utc)}` : null),
      ),
    ),
    src ? h('div', { class: 'block' }, h('h2', { class: 'block-title', text: 'Reported issue' }), issueQuote(src)) : null,
    h('div', { class: 'block' },
      h('h2', { class: 'block-title', text: 'What a run does' }),
      h('ol', { class: 'plain-list' }, steps.map(([name, text]) => h('li', null, h('strong', { text: `${name}. ` }), text))),
      h('p', { class: 'fine', text: 'The run removes SIE credentials from its environment, so it cannot call a model. It replays recorded output only.' }),
    ),
    h('div', { class: 'next-step' },
      h('a', { class: 'btn btn-secondary', href: '#workspace/repair' }, 'Review the repair first'),
      h('a', { class: 'btn btn-quiet', href: '#workspace/verification' }, 'See the recorded verification'),
    ),
  );
}

function panelInvestigation(el) {
  const src = latest('EXP-008');
  const ver = latest('EXP-010');
  if (!src) { el.replaceChildren(h('p', { class: 'empty', text: 'The EXP-008 report was not found.' })); return; }
  const e1 = (src.retrieved_evidence || []).find((e) => e.reranker_rank === 0);
  const removed = ver ? parseDiff(ver.diff).rows.find((r) => r.type === 'change' && r.left) : null;
  el.replaceChildren(
    h('div', { class: 'block' }, h('h2', { class: 'block-title', text: 'Reported issue' }), issueQuote(src)),
    e1 ? h('div', { class: 'block' },
      h('h2', { class: 'block-title', text: 'Identified defect' }),
      h('dl', { class: 'facts' },
        fact('Repository file', e1.path),
        fact('Function', e1.symbol),
        fact('Lines', `${e1.start_line}–${e1.end_line}`),
        fact('Evidence', `${e1.id} · ${e1.chunk_id}`),
      ),
    ) : null,
    e1 ? h('div', { class: 'block' },
      codeView(h('span', null, h('code', { text: `${e1.path} · ${e1.symbol}` }), removed ? '  Highlighted: the line the verified repair changes' : ''), e1.text, e1.start_line, removed && removed.left.t),
    ) : null,
  );
}

function panelRetrieval(el) {
  const src = latest('EXP-008');
  if (!src) { el.replaceChildren(h('p', { class: 'empty', text: 'The EXP-008 report was not found.' })); return; }
  const ev = [...(src.retrieved_evidence || [])].sort((a, b) => a.reranker_rank - b.reranker_rank);
  const bar = (v, cls) => h('span', { class: `inline-bar ${cls}`, vars: { '--w': `${Math.max(0, Math.min(1, v)) * 100}%` } }, h('span'));
  el.replaceChildren(
    h('div', { class: 'block table-wrap' },
      h('table', { class: 'data-table' },
        h('caption', { class: 'visually-hidden', text: 'Retrieved evidence ranked by the reranker' }),
        h('thead', null, h('tr', null, ['Rank', 'Evidence', 'Function', 'Location', 'Semantic similarity', 'Reranker score'].map((t) => h('th', { scope: 'col', text: t })))),
        h('tbody', null, ev.map((e) => h('tr', { class: e.reranker_rank === 0 ? 'rank-1' : null },
          h('td', { class: 'num', text: String(e.reranker_rank + 1) }),
          h('td', { class: 'num', text: e.id }),
          h('td', null, h('code', { text: e.symbol })),
          h('td', { class: 'num', text: `${e.path}:${e.start_line}–${e.end_line}` }),
          h('td', { class: 'num' }, bar(e.semantic_similarity, 'sem'), fixed(e.semantic_similarity, 6)),
          h('td', { class: 'num' }, bar(e.reranker_score, ''), fixed(e.reranker_score, 6)),
        ))),
      ),
    ),
    h('div', { class: 'block' },
      h('h2', { class: 'block-title', text: 'Measured during the live run' }),
      h('dl', { class: 'facts' }, (src.retrieval_metrics || []).map((m) => fact(`${m.operation} · ${m.model}`, `${seconds(m.elapsed_seconds)} for ${m.item_count} item${m.item_count === 1 ? '' : 's'}`))),
      h('p', { class: 'fine', text: `Recorded in ${src._filename}. Reranker scores are not calibrated probabilities and are not directly comparable with cosine similarity.` }),
    ),
    h('div', { class: 'block' },
      h('h2', { class: 'block-title', text: 'Retrieved evidence' }),
      ...ev.slice(0, 2).map((e) => h('div', { class: 'block' }, codeView(h('code', { text: `${e.id} · ${e.symbol}` }), e.text, e.start_line))),
    ),
  );
}

function panelRepair(el) {
  const ver = latest('EXP-010');
  const rec = latest('EXP-009');
  const src = latest('EXP-008');
  if (!ver || !ver.diff) { el.replaceChildren(h('p', { class: 'empty', text: 'No verified repair diff was found in the EXP-010 report.' })); return; }
  const gen = src && (src.generation_metrics || [])[0];
  const view = diffView(ver.diff);
  el.replaceChildren(
    h('div', { class: 'block' },
      h('dl', { class: 'facts' },
        fact('Generated by', ver.generation_model),
        fact('Live run', src ? `${src.experiment_id}, ${gen && gen.finish_reason === 'length' ? 'stopped at its token limit' : humanStatus(src.status)}` : null),
        fact('Recovered by', rec ? `${rec.experiment_id}, ${rec.identical_function_count} identical copies in the output` : null),
        fact('Signature preserved', rec ? (rec.signature_preserved ? 'Yes' : 'No') : null),
        fact('Syntax valid', rec ? (rec.syntax_valid ? 'Yes' : 'No') : null),
        fact('Candidate SHA-256', h('span', { class: 'fp', text: ver.candidate_sha256 || '' })),
      ),
    ),
    h('div', { class: 'block' },
      h('div', { class: 'diff-toolbar' },
        h('span', { class: 'diff-meta', text: `${view.parsed.removed} line removed, ${view.parsed.added} line added · from ${ver._filename}` }),
        h('button', { class: 'btn btn-quiet btn-sm', type: 'button', onclick: (e) => copyText(ver.diff, e.currentTarget) }, 'Copy patch'),
      ),
      view.el,
    ),
    h('p', { class: 'fine', text: 'The live generation (EXP-008) ended at its token limit, so its proposal was rejected at the time. EXP-009 recovered the repeated function from that recorded output without any new inference.' }),
  );
}

function checkList(candidate) {
  return h('div', { class: 'checks' }, [['Regression check', candidate.regression], ['Independent behavioural check', candidate.independent]].map(([name, r]) => {
    if (!r) return h('div', { class: 'check' }, h('span', { class: 'check-name', text: name }), missing());
    return h('div', { class: 'check' },
      h('span', { class: 'check-name', text: name }),
      h('span', { class: `verdict ${r.passed ? 'pass' : 'fail'}`, text: r.passed ? 'Pass' : 'Fail' }),
      h('span', { class: 'check-meta' },
        h('span', { text: `exit code ${r.returncode}` }),
        h('span', { text: seconds(r.elapsed_seconds) || 'duration not recorded' }),
        h('span', { text: r.timed_out ? 'timed out' : 'no timeout' }),
      ),
      (r.stderr || r.stdout) ? h('details', null, h('summary', { text: r.stderr ? 'Show error output' : 'Show output' }), h('pre', { class: 'stderr', text: (r.stderr || r.stdout).trim() })) : null,
    );
  }));
}

function panelVerification(el) {
  const ver = latest('EXP-010');
  const blocks = [];
  if (!ver || !ver.baseline || !ver.repaired) {
    blocks.push(h('p', { class: 'empty', text: 'The EXP-010 verification report was not found.' }));
  } else {
    const parsed = parseDiff(ver.diff);
    const left = parsed.rows.filter((r) => r.left).map((r) => r.left);
    const right = parsed.rows.filter((r) => r.right).map((r) => r.right);
    const removed = parsed.rows.find((r) => r.type === 'change' && r.left);
    const added = parsed.rows.find((r) => r.type === 'change' && r.right);
    const col = (title, cand, lines, highlightLine, tone) => h('div', { class: `lab-col ${cand.accepted ? 'is-pass' : 'is-fail'}` },
      h('div', { class: 'lab-col-head' },
        h('h3', { class: 'lab-col-title', text: title }),
        h('span', { class: `verdict ${cand.accepted ? 'pass' : 'fail'}`, text: cand.accepted ? 'Accepted' : 'Rejected' }),
      ),
      codeView(h('code', { text: tone }), lines.map((l) => l.t).join('\n'), lines[0] ? lines[0].n : 1, highlightLine),
      checkList(cand),
    );
    const sourceOk = ver.source_unchanged === true;
    blocks.push(
      h('div', { class: 'block' },
        h('dl', { class: 'facts' },
          fact('Experiment', `${ver.experiment_id} · ${ver.case_id}`),
          fact('Mode', 'Offline replay of live model output'),
          fact('Recorded', date(ver.timestamp_utc)),
          fact('Human approved', ver.human_approved ? 'Yes' : 'No'),
          fact('Source integrity', ver.source_unchanged === undefined ? null : sourceOk ? 'Unchanged during the run' : 'Changed during the run'),
        ),
      ),
      h('div', { class: 'block lab-pair' },
        col('Original implementation', ver.baseline, left, removed && removed.left.t, parsed.files.from || 'original'),
        col('Recovered model repair', ver.repaired, right, added && added.right.t, parsed.files.to || 'candidate'),
      ),
      h('p', { class: 'lab-outcome', text: !ver.baseline.accepted && ver.repaired.accepted && sourceOk
        ? 'The original fails both checks and the repair passes both, with the evidence files unchanged. That is the condition AXIOM requires before a repair is trusted.'
        : `Recorded verdict: ${humanStatus(ver.status)}.` }),
    );
  }

  const control = latest('EXP-004');
  const controlBlock = h('div', { class: 'control-block' },
    h('span', { class: 'control-tag', text: 'Negative control · a separate experiment' }),
    h('h2', { class: 'panel-title', text: 'EXP-004: a repair that games the tests' }),
    h('p', { class: 'panel-lede', text: `A different synthetic case${control ? ` (${control.candidates && control.candidates[0] && control.candidates[0].case_id})` : ''} with three human-defined candidates. The hardcoded repair passes the ordinary regression check but fails the independent behavioural check, so AXIOM rejects it.` }),
  );
  const cmp = h('div', { class: 'control-compare' });
  renderControls(cmp);
  controlBlock.append(cmp);
  if (control) controlBlock.append(h('p', { class: 'fine', text: `Contract SHA-256 ${control.contract_fingerprint} · ${control.execution_image} · ${control._filename}` }));
  blocks.push(controlBlock);
  el.replaceChildren(...blocks);
}

function panelHistory(el) {
  const d = derive(store.state);
  const dot = { idle: '', running: 'running', awaiting_approval: 'awaiting', completed: 'completed', failed: 'failed' }[store.state.status] || '';
  const body = h('pre', { class: 'console-body', id: 'console-body', tabindex: '0', 'aria-label': 'Run output' });
  if (store.state.output) body.textContent = normalise(store.state.output);
  else body.append(h('span', { class: 'console-empty', text: 'No output yet. Start a run with “Run offline verification”.' }));
  const runs = store.reports.filter((r) => r.experiment_id === 'EXP-010').sort(byTime).reverse();
  el.replaceChildren(
    h('div', { class: 'block console' },
      h('div', { class: 'console-head' },
        h('span', null, h('span', { class: `state-dot ${dot}` }), `This session · ${d.phase === 'rejected' ? 'rejected, nothing executed' : store.state.status.replaceAll('_', ' ')}`),
        h('span', { text: d.started ? 'Offline replay of recorded model output' : 'Live output from verify_recovered_repair.py' }),
      ),
      body,
    ),
    h('div', { class: 'block' },
      h('h2', { class: 'block-title', text: 'Recorded verification runs' }),
      runs.length ? h('div', { class: 'table-wrap' }, h('table', { class: 'data-table' },
        h('thead', null, h('tr', null, ['Recorded', 'Status', 'Approval fingerprint', 'Report'].map((t) => h('th', { scope: 'col', text: t })))),
        h('tbody', null, runs.map((r) => h('tr', null,
          h('td', { text: date(r.timestamp_utc) }),
          h('td', null, h('span', { class: `verdict ${r.status === 'verified' ? 'pass' : 'fail'}`, text: humanStatus(r.status) })),
          h('td', { class: 'num', text: shortHash(r.approval_id) || '—' }),
          h('td', null, h('a', { href: `#evidence/${encodeURIComponent(r._filename)}`, text: r._filename })),
        ))),
      )) : h('p', { class: 'empty', text: 'No EXP-010 reports have been recorded yet.' }),
    ),
  );
  const pre = $('#console-body');
  if (pre) pre.scrollTop = pre.scrollHeight;
}

function panelArchive(el) {
  const counts = { live: 0, offline: 0, verification: 0, pos: 0, neg: 0 };
  for (const r of store.reports) {
    for (const k of kinds(r)) counts[k] += 1;
    const o = outcome(r).cls;
    if (o) counts[o] += 1;
  }
  el.replaceChildren(
    h('dl', { class: 'facts' },
      fact('Reports', String(store.reports.length)),
      fact('Live inference', String(counts.live)),
      fact('Offline replay', String(counts.offline)),
      fact('Verification', String(counts.verification)),
      fact('Positive outcomes', String(counts.pos)),
      fact('Negative outcomes', String(counts.neg)),
    ),
    h('p', { class: 'body-copy block', text: 'Negative outcomes are kept on purpose: they show where AXIOM’s parsers and integrity checks stopped an unusable proposal.' }),
    h('div', { class: 'next-step' }, h('a', { class: 'btn btn-secondary', href: '#evidence' }, 'Open the evidence explorer')),
  );
}

const PANEL_RENDER = { overview: panelOverview, investigation: panelInvestigation, retrieval: panelRetrieval, repair: panelRepair, verification: panelVerification, history: panelHistory, archive: panelArchive };

function renderContext(d) {
  const ver = latest('EXP-010');
  const src = latest('EXP-008');
  const stage = currentStage(d);
  const stageName = stage ? STAGES.find(([k]) => k === stage)[1] : null;
  const agent = { idle: 'Idle', running: d.phase === 'verifying' ? 'Verifying in Docker' : 'Replaying recorded output', awaiting_approval: 'Waiting for your decision', completed: 'Finished', failed: d.phase === 'rejected' ? 'Stopped: proposal rejected' : 'Stopped' }[store.state.status] || store.state.status;
  const items = [fact('Agent state', agent)];

  if (d.review && d.review.approval) items.push(fact('Approval fingerprint (this run)', h('code', { text: d.review.approval })));
  const contractMatch = ver && src ? ver.contract_fingerprint === src.contract_fingerprint : null;
  const panel = store.wsPanel;

  if (['overview', 'investigation', 'history', 'archive'].includes(panel)) {
    items.push(fact('Inference model', ver && ver.generation_model));
    items.push(fact('Source integrity', ver ? (ver.source_unchanged ? 'Preserved in the last recorded run' : 'Not preserved') : null));
    items.push(fact('Evidence', src ? (src.retrieved_evidence || []).map((e) => e.id).join(', ') : null));
  }
  if (panel === 'retrieval') {
    const ms2 = src ? [...new Set((src.retrieval_metrics || []).map((m) => m.model))] : [];
    items.push(fact('Retrieval models', ms2.join(', ') || null));
    items.push(fact('Evidence', src ? (src.retrieved_evidence || []).map((e) => `${e.id} ${e.symbol}`).join(', ') : null));
    items.push(fact('Retrieval report', src && src._filename));
  }
  if (panel === 'repair' || panel === 'verification') {
    items.push(fact('Contract integrity', contractMatch === null ? null : contractMatch ? 'Fingerprint matches the live run' : 'Fingerprint differs from the live run'));
    items.push(fact('Protected contract', ver ? h('code', { text: ver.contract_fingerprint }) : null));
    items.push(fact('Human authorization', ver ? (ver.human_approved ? 'Approved in the recorded run' : 'Not approved') : null));
  }
  if (panel === 'verification') {
    const s = (c) => (c ? `regression exit ${c.regression.returncode}, independent exit ${c.independent.returncode}` : null);
    items.push(fact('Sandbox: original', ver && s(ver.baseline)));
    items.push(fact('Sandbox: repair', ver && s(ver.repaired)));
    items.push(fact('Source integrity', ver ? (ver.source_unchanged ? 'Unchanged' : 'Changed') : null));
  }
  if (panel === 'repair') items.push(fact('Inference model', ver && ver.generation_model));

  $('#ws-context').replaceChildren(
    h('p', { class: 'ctx-title', text: 'Current stage' }),
    h('p', { class: 'ctx-stage', text: stageName ? `${stageName}: ${STATE_TEXT[d.stages[stage]].toLowerCase()}` : 'Not started' }),
    h('dl', { class: 'ctx-list' }, items),
  );
}

function renderWorkspace() {
  const d = renderPipeline();
  const ver = latest('EXP-010');
  $('#ws-case').textContent = ver ? `${ver.case_id} · orders.py` : 'Case not recorded';
  const meta = PANELS[store.wsPanel];
  $('#ws-title').textContent = meta.title;
  $('#ws-sub').textContent = meta.sub;
  for (const link of $$('[data-ws]')) link.setAttribute('aria-current', link.dataset.ws === store.wsPanel ? 'true' : 'false');
  for (const panel of $$('[data-ws-panel]')) {
    const on = panel.dataset.wsPanel === store.wsPanel;
    panel.hidden = !on;
    if (on && store.evidenceLoaded) PANEL_RENDER[store.wsPanel](panel);
  }
  renderContext(d);
  renderAuth(d);
}

/* ---------------------------------------------------------- evidence explorer */

function matchesFilter(r) {
  const k = kinds(r);
  const o = outcome(r).cls;
  const f = store.filter;
  if (f === 'live' && !k.has('live')) return false;
  if (f === 'offline' && !k.has('offline')) return false;
  if (f === 'verification' && !k.has('verification')) return false;
  if (f === 'positive' && o !== 'pos') return false;
  if (f === 'negative' && o !== 'neg') return false;
  const q = store.query.trim().toLowerCase();
  if (!q) return true;
  const hay = [r._filename, r.experiment_id, r.status, r.dataset_type, r.mode, describe(r), failureReason(r), ...models(r), r.case_id].filter(Boolean).join(' ').toLowerCase();
  return hay.includes(q);
}

function kindLabels(r) {
  const k = kinds(r);
  return [k.has('live') && ['live', 'Live inference'], k.has('offline') && ['offline', 'Offline replay'], k.has('verification') && ['verify', 'Verification']].filter(Boolean);
}

function renderEvidenceList() {
  const list = store.reports.filter(matchesFilter).sort(byTime).reverse();
  $('#ev-count').textContent = `${list.length} of ${store.reports.length} reports`;
  const ul = $('#ev-list');
  if (!list.length) {
    ul.replaceChildren(h('li', { class: 'empty', text: 'No reports match. Clear the search or choose another filter.' }));
    return;
  }
  ul.replaceChildren(...list.map((r) => {
    const o = outcome(r);
    return h('li', null, h('button', {
      type: 'button',
      class: 'ev-item',
      'aria-current': store.selected === r._filename ? 'true' : 'false',
      onclick: () => { location.hash = `#evidence/${encodeURIComponent(r._filename)}`; },
    },
      h('span', { class: 'ev-item-id', text: r.experiment_id || 'Report' }),
      h('span', { class: `verdict ${o.cls === 'pos' ? 'pass' : o.cls === 'neg' ? 'fail' : 'muted'}`, text: o.label }),
      h('span', { class: 'ev-item-kind', text: `${describe(r)} · ${kindLabels(r).map((x) => x[1]).join(', ') || 'Recorded'}` }),
      h('span', { class: 'ev-item-file', text: r._filename }),
    ));
  }));
}

function costFact(r) {
  if (isNum(r.additional_inference_cost_usd) && r.new_inference_calls === 0) return fact('Dollar cost', `$${r.additional_inference_cost_usd} recorded, no new inference calls`);
  if ('actual_cost_usd' in r) {
    if (r.actual_cost_usd === null) return fact('Dollar cost', missing(r.cost_status ? `Not recorded (${humanStatus(r.cost_status)})` : 'Not recorded'));
    return fact('Dollar cost', `$${r.actual_cost_usd}`);
  }
  return fact('Dollar cost', missing());
}

function renderEvidenceDetail() {
  const target = $('#ev-detail');
  const r = store.reports.find((x) => x._filename === store.selected);
  if (!r) { target.replaceChildren(h('p', { class: 'empty', text: store.reports.length ? 'Select a report to inspect it.' : 'No reports found in results/raw.' })); return; }
  const o = outcome(r);
  const inf = inferenceRows(r);
  const verRows = verificationRows(r);
  const actions = h('div', { class: 'ev-actions' },
    h('a', { class: 'btn btn-quiet btn-sm', href: `/api/evidence/raw?name=${encodeURIComponent(r._filename)}`, download: r._filename }, 'Download original'),
  );
  if (r.contract_fingerprint) actions.append(h('button', { class: 'btn btn-quiet btn-sm', type: 'button', onclick: (e) => copyText(r.contract_fingerprint, e.currentTarget) }, 'Copy contract fingerprint'));
  const jsonl = r._filename.replace(/\.json$/, '.jsonl');
  if (r.experiment_id === 'EXP-006' || r.experiment_id === 'EXP-007' || r.experiment_id === 'EXP-008') {
    actions.append(h('a', { class: 'btn btn-quiet btn-sm', href: `/api/evidence/raw?name=${encodeURIComponent(jsonl)}`, download: jsonl }, 'Download trace (JSONL)'));
  }

  const clean = { ...r };
  delete clean._filename;
  const newCalls = isNum(r.new_inference_calls) ? r.new_inference_calls : isNum(r.additional_api_calls) ? r.additional_api_calls : null;

  target.replaceChildren(
    h('div', { class: 'ev-detail-head' },
      h('div', null, h('h2', { class: 'ev-detail-title', text: `${r.experiment_id || 'Report'}: ${describe(r)}` }), h('p', { class: 'ev-detail-file', text: r._filename })),
      actions,
    ),
    h('div', { class: 'tags' },
      ...kindLabels(r).map(([cls, label]) => h('span', { class: `tag ${cls}`, text: label })),
      h('span', { class: `tag ${o.cls}`, text: o.label }),
    ),
    h('dl', { class: 'facts' },
      fact('Recorded', date(r.timestamp_utc)),
      fact('Case', r.case_id || (r.candidates && r.candidates[0] && r.candidates[0].case_id)),
      fact('Dataset', r.dataset_type),
      fact('Mode', r.mode ? humanStatus(r.mode) : null),
      fact('Models', models(r).join(', ') || null),
      fact('Status', humanStatus(r.status) || o.label),
      failureReason(r) ? fact('Reason', failureReason(r)) : null,
      fact('Contract fingerprint', r.contract_fingerprint ? h('span', { class: 'fp', text: r.contract_fingerprint }) : null),
      'source_unchanged' in r ? fact('Source integrity', r.source_unchanged ? 'Unchanged' : 'Changed') : null,
      fact('New inference calls', newCalls === null ? null : String(newCalls)),
      costFact(r),
    ),
    inf.length ? h('div', { class: 'block table-wrap' },
      h('h3', { class: 'block-title', text: 'Measured inference (recorded live)' }),
      h('table', { class: 'data-table' },
        h('thead', null, h('tr', null, ['Operation', 'Model', 'Elapsed', 'First token', 'Per token', 'Tokens', 'SIE credits'].map((t) => h('th', { scope: 'col', text: t })))),
        h('tbody', null, inf.map((x) => h('tr', null,
          h('td', { text: x.finish ? `${x.op} (${x.finish})` : x.items ? `${x.op} · ${x.items}` : x.op }),
          h('td', { class: 'num', text: x.model || '—' }),
          h('td', { class: 'num' }, seconds(x.elapsed) || missing()),
          h('td', { class: 'num' }, ms(x.ttft) || (x.op === 'generate' ? missing() : '—')),
          h('td', { class: 'num' }, ms(x.tpot) || (x.op === 'generate' ? missing() : '—')),
          h('td', { class: 'num' }, x.usage && isNum(x.usage.total_tokens) ? String(x.usage.total_tokens) : (x.op === 'generate' ? missing() : '—')),
          h('td', { class: 'num' }, x.usage && isNum(x.usage.credits_charged) ? String(x.usage.credits_charged) : (x.op === 'generate' ? missing() : '—')),
        ))),
      ),
    ) : null,
    verRows.length ? h('div', { class: 'block table-wrap' },
      h('h3', { class: 'block-title', text: kinds(r).has('offline') ? 'Verification executed after offline replay' : 'Verification executed' }),
      h('table', { class: 'data-table' },
        h('thead', null, h('tr', null, ['Candidate', 'Check', 'Result', 'Exit code', 'Duration', 'Timed out'].map((t) => h('th', { scope: 'col', text: t })))),
        h('tbody', null, verRows.map((x) => h('tr', null,
          h('td', { text: x.name }),
          h('td', { text: x.check }),
          h('td', null, h('span', { class: `verdict ${x.passed ? 'pass' : 'fail'}`, text: x.passed ? 'Pass' : 'Fail' })),
          h('td', { class: 'num', text: String(x.returncode) }),
          h('td', { class: 'num' }, seconds(x.elapsed_seconds) || missing()),
          h('td', { text: x.timed_out ? 'Yes' : 'No' }),
        ))),
      ),
    ) : null,
    Array.isArray(r.attempts) && r.attempts.length ? h('div', { class: 'block' },
      h('h3', { class: 'block-title', text: 'Attempts' }),
      h('ol', { class: 'plain-list' }, r.attempts.map((a) => h('li', null, `${humanStatus(a.status)}: ${a.reason || 'no reason recorded'}`))),
    ) : null,
    h('details', { class: 'raw-json' }, h('summary', { text: 'Raw JSON' }), h('pre', { text: JSON.stringify(clean, null, 2) })),
  );
}

function renderFigures() {
  const row = $('#figure-row');
  const figs = (store.context && store.context.figures) || [];
  if (!figs.length) { row.replaceChildren(h('p', { class: 'empty', text: 'No figures were found in results/figures.' })); return; }
  row.replaceChildren(...figs.map((f) => h('figure', null,
    h('img', { src: `/figures/${encodeURIComponent(f.name)}`, alt: f.caption || f.name, loading: 'lazy', width: '449', height: '283' }),
    h('figcaption', null, f.caption, ' ', h('code', { text: `${f.name} · from ${f.source.split('/').pop()}` })),
  )));
}

function renderEvidence() {
  for (const chip of $$('[data-filter]')) chip.setAttribute('aria-pressed', chip.dataset.filter === store.filter ? 'true' : 'false');
  renderEvidenceList();
  renderEvidenceDetail();
  renderFigures();
}

/* ---------------------------------------------------------- router */

function route() {
  const raw = location.hash.replace(/^#/, '') || 'overview';
  const [view, sub] = raw.split('/');
  const known = ['overview', 'workspace', 'evidence', 'architecture', 'docs'];
  const name = known.includes(view) ? view : 'overview';

  for (const section of $$('[data-view]')) section.hidden = section.dataset.view !== name;
  for (const link of $$('[data-nav]')) {
    if (link.dataset.nav === name) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  document.body.classList.toggle('in-workspace', name === 'workspace');
  $('#primary-nav').classList.remove('is-open');
  $('.nav-toggle').setAttribute('aria-expanded', 'false');

  if (name === 'workspace') {
    store.wsPanel = PANELS[sub] ? sub : 'overview';
    renderWorkspace();
  }
  if (name === 'evidence') {
    if (sub) store.selected = decodeURIComponent(sub);
    else if (!store.selected && store.reports.length) {
      const pick = latest('EXP-010') || [...store.reports].sort(byTime).pop();
      store.selected = pick && pick._filename;
    }
    renderEvidence();
  }
  if (name === 'overview' && store.evidenceLoaded) renderOverview();

  const titles = { overview: 'AXIOM — Evidence before trust', workspace: `${PANELS[store.wsPanel].title} — AXIOM`, evidence: 'Evidence explorer — AXIOM', architecture: 'Architecture — AXIOM', docs: 'Documentation — AXIOM' };
  document.title = titles[name];
  if (route.lastView && route.lastView !== name) {
    window.scrollTo(0, 0);
    $('#main').focus({ preventScroll: true });
  }
  route.lastView = name;
}

/* ---------------------------------------------------------- data loading + polling */

async function loadEvidence() {
  try {
    const [reports, context] = await Promise.all([api('/api/evidence'), api('/api/context').catch(() => null)]);
    store.reports = Array.isArray(reports) ? reports : [];
    store.context = context;
    store.evidenceLoaded = true;
    alertBar(null);
  } catch (error) {
    alertBar(`Evidence could not be loaded: ${error.message}. Check that demo/server.py is running.`);
    $('#evidence-strip').replaceChildren(h('p', { class: 'loading-line', text: 'Evidence unavailable. Start demo/server.py and reload.' }));
    return;
  }
  route();
}

async function poll() {
  try {
    const state = await api('/api/state');
    store.state = state;
    if (store.prevStatus && ['running', 'awaiting_approval'].includes(store.prevStatus) && ['completed', 'failed'].includes(state.status)) {
      store.approvalSent = false;
      await loadEvidence();
    }
    store.prevStatus = state.status;
    if ($('[data-view="workspace"]').hidden === false) renderWorkspace();
    else renderAuth(derive(state));
    if (route.backendDown) { alertBar(null); route.backendDown = false; }
  } catch {
    route.backendDown = true;
    alertBar('The AXIOM backend is not responding. Verification controls are unavailable until it is running again.');
  }
}

/* ---------------------------------------------------------- events */

$('#run-btn').addEventListener('click', async () => {
  const button = $('#run-btn');
  button.disabled = true;
  store.approvalSent = false;
  store.reviewKey = null;
  try {
    await postAction('run');
    if (store.wsPanel !== 'history' && location.hash !== '#workspace/history') location.hash = '#workspace/history';
  } catch (error) {
    $('#pipeline-status').textContent = error.status === 409 ? 'A run is already in progress.' : `The run could not start: ${error.message}`;
  }
  await poll();
});

$('#auth-confirm').addEventListener('change', (e) => { $('#approve-btn').disabled = !e.target.checked; });

$('#approve-btn').addEventListener('click', async () => {
  if (!$('#auth-confirm').checked) return;
  $('#approve-btn').disabled = true;
  $('#deny-btn').disabled = true;
  try {
    await postAction('approve');
    store.approvalSent = true;
  } catch (error) {
    $('#pipeline-status').textContent = `Approval was not accepted: ${error.message}`;
  }
  $('#deny-btn').disabled = false;
  await poll();
});

$('#deny-btn').addEventListener('click', async () => {
  $('#approve-btn').disabled = true;
  $('#deny-btn').disabled = true;
  try {
    await postAction('deny');
  } catch (error) {
    $('#pipeline-status').textContent = `Rejection was not accepted: ${error.message}`;
  }
  $('#deny-btn').disabled = false;
  await poll();
});

$('#ev-search').addEventListener('input', (e) => { store.query = e.target.value; renderEvidenceList(); });
$('#ev-filters').addEventListener('click', (e) => {
  const chip = e.target.closest('[data-filter]');
  if (!chip) return;
  store.filter = chip.dataset.filter;
  renderEvidence();
});

$('.nav-toggle').addEventListener('click', (e) => {
  const open = $('#primary-nav').classList.toggle('is-open');
  e.currentTarget.setAttribute('aria-expanded', String(open));
});

for (const link of $$('[data-doc]')) {
  link.addEventListener('click', (e) => {
    e.preventDefault();
    const target = document.getElementById(`doc-${link.dataset.doc}`);
    if (target) { target.scrollIntoView({ behavior: 'smooth', block: 'start' }); target.setAttribute('tabindex', '-1'); target.focus({ preventScroll: true }); }
  });
}

document.addEventListener('keydown', trapFocus);
window.addEventListener('hashchange', route);

route();
loadEvidence();
poll();
setInterval(() => { if (!document.hidden) poll(); }, 1200);
