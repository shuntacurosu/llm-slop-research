#!/usr/bin/env node
// slop-verify: hand code-review findings to an execution-capable verifier
// (claude -p in a throwaway git worktree) and collect report.md + verdicts.json.
//
// Usage:
//   node verify-findings.mjs --repo <path> --findings <file|-> --scope <text>
//        [--rev <commit>] [--snapshot] [--profile <name|path>] [--out <dir>]
//        [--venv auto|reuse|sync] [--policy <path>] [--budget <usd>] [--model opus] [--effort xhigh]
//        [--keep] [--dry-run] [--run-id <id>] [--idle-min <min>] [--max-min <min>]
//
// Watchdog: the verifier is stopped when verdicts.json and report.md have sat
// unchanged for --idle-min minutes (it has finished but its process has not
// exited), or when the run passes --max-min minutes.
//
// --findings -: read the findings from standard input. The run writes
// <out>/run.json as it goes and, at the end, <out>/delivery.md (the text to hand
// back to the session).

import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SELF = fileURLToPath(import.meta.url);
const ROOT = path.resolve(path.dirname(SELF), '..');
const slash = p => p.replace(/\\/g, '/');

function parseArgs(argv) {
  const a = { rev: 'HEAD', profile: 'sionna', budget: '40', model: 'opus', effort: 'xhigh', venv: 'auto', 'idle-min': '10', 'max-min': '120' };
  const flags = new Set(['snapshot', 'keep', 'dry-run']);
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (!k.startsWith('--')) throw new Error('unexpected argument: ' + k);
    const name = k.slice(2);
    if (flags.has(name)) { a[name] = true; continue; }
    const v = argv[++i];
    if (v === undefined) throw new Error('missing value for ' + k);
    a[name] = v;
  }
  for (const req of ['repo', 'findings', 'scope']) if (!a[req]) throw new Error('--' + req + ' is required');
  if (!['auto', 'reuse', 'sync'].includes(a.venv)) throw new Error('--venv must be auto, reuse or sync');
  if (a.snapshot && a.rev !== 'HEAD') throw new Error('--snapshot works on the working tree, so it cannot be combined with --rev');
  return a;
}

function git(cwd, args, opts = {}) {
  const r = spawnSync('git', ['-C', cwd, ...args], {
    windowsHide: true, encoding: 'utf8', maxBuffer: 1 << 28, env: { ...process.env, ...(opts.env || {}) },
  });
  if (opts.allowFail) return r;
  if (r.status !== 0) throw new Error('git ' + args.join(' ') + ' failed (' + r.status + '): ' + r.stderr);
  return r.stdout.trim();
}

function parseFindings(text) {
  const tryParse = s => { try { return JSON.parse(s); } catch { return undefined; } };
  let v = tryParse(text.trim());
  if (v === undefined) {
    const blocks = [...text.matchAll(/```(?:json)?[ \t]*\r?\n([\s\S]*?)\r?\n```/g)]
      .map(m => tryParse(m[1])).filter(x => x !== undefined);
    v = blocks.find(b => Array.isArray(b) || Array.isArray(b && b.findings));
  }
  if (v && !Array.isArray(v) && Array.isArray(v.findings)) v = v.findings;
  if (!Array.isArray(v)) throw new Error('no findings array in the --findings input');
  const haveIds = v.every(f => Number.isInteger(f.id)) && new Set(v.map(f => f.id)).size === v.length;
  return v.map((f, i) => haveIds ? f : { id: i + 1, ...f });
}

// Commit the working tree (tracked changes + untracked, not ignored files) without
// touching the user's index or files: a throwaway index file builds the tree.
function snapshotCommit(repo) {
  const gitDir = git(repo, ['rev-parse', '--absolute-git-dir']);
  const idx = path.join(gitDir, 'slop-verify-index-' + process.pid);
  const env = { GIT_INDEX_FILE: idx };
  try {
    git(repo, ['read-tree', 'HEAD'], { env });
    git(repo, ['add', '-A'], { env });
    const tree = git(repo, ['write-tree'], { env });
    const who = { GIT_AUTHOR_NAME: 'slop-verify', GIT_AUTHOR_EMAIL: 'slop-verify@localhost',
      GIT_COMMITTER_NAME: 'slop-verify', GIT_COMMITTER_EMAIL: 'slop-verify@localhost' };
    return git(repo, ['commit-tree', tree, '-p', 'HEAD', '-m', 'slop-verify snapshot'], { env: who });
  } finally {
    fs.rmSync(idx, { force: true });
  }
}

function loadProfile(nameOrPath) {
  const p = fs.existsSync(nameOrPath) ? nameOrPath : path.join(ROOT, 'profiles', nameOrPath + '.json');
  return JSON.parse(fs.readFileSync(p, 'utf8'));
}

const fill = (s, vars) => s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));

function newRunId() {
  const d = new Date();
  const p = n => String(n).padStart(2, '0');
  return d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + '-' + p(d.getHours()) + p(d.getMinutes()) + p(d.getSeconds())
    + '-' + Math.random().toString(16).slice(2, 6);
}

function validateVerdicts(v, reviewIds) {
  const problems = [];
  if (!Array.isArray(v)) return { problems: ['verdicts is not an array'], missing: reviewIds };
  const enums = {
    origin: ['review', 'new'], event: ['reproduced', 'not_reproduced', 'unproven'],
    harm: ['yes', 'conditional', 'none', 'unproven'], proof: ['L0', 'L1', 'L2', 'L3'],
    severity: ['Important', 'Important-env', 'Nit'],
  };
  for (const x of v) {
    for (const [k, allowed] of Object.entries(enums)) {
      if (!allowed.includes(x[k])) problems.push('id ' + x.id + ': ' + k + '=' + JSON.stringify(x[k]));
    }
    if (typeof x.env_blocked !== 'boolean') problems.push('id ' + x.id + ': env_blocked=' + JSON.stringify(x.env_blocked));
    if (typeof x.contract_unknown !== 'boolean') problems.push('id ' + x.id + ': contract_unknown=' + JSON.stringify(x.contract_unknown));
  }
  const got = new Set(v.filter(x => x.origin === 'review').map(x => x.id));
  const missing = reviewIds.filter(i => !got.has(i));
  const extra = [...got].filter(i => !reviewIds.includes(i));
  if (extra.length) problems.push('review ids not in the input: ' + extra.join(', '));
  return { problems, missing };
}

const firstSentence = s => String(s || '').split(/(?<=[.。])\s/)[0].slice(0, 300);

// The text handed back to the session: verified findings grouped by severity, or,
// when the run did not produce verdicts, the review's own findings marked unverified.
function composeDelivery(run, findings, verdicts) {
  const L = [];
  const meta = '検証基準: ' + (run.policy || '?') + '、' + (run.durationMin ?? '?') + ' 分、'
    + (typeof run.costUsd === 'number' ? run.costUsd.toFixed(2) + ' USD' : '費用不明');
  if (Array.isArray(verdicts)) {
    L.push('[slop-verify] 直前の /code-review の指摘 ' + findings.length + ' 件を、実行できる検証役が検証しました（' + meta + '）。');
    if (run.status !== 'ok') {
      L.push('注意: 検証の点検を通っていません（状態: ' + run.status + '）。' + JSON.stringify(run.checks || {}));
    }
    if (run.watchdog) L.push('注意: ' + run.watchdog.reason);
    L.push('「証明された Important」と「Important（実害未証明・実行環境）」は直す対象です。',
      '「未証明・契約不明」は、自分で直すか見送るかを決めず、利用者に判断を求めてください（未証明は、誤りの証拠ではありません）。',
      '「Nit」は見送ってよく、根拠を見送る理由（Review notes）に使えます。', '');
    const byId = new Map(findings.map(f => [f.id, f]));
    const open = v => v.event === 'unproven' || v.harm === 'unproven' || v.contract_unknown === true;
    const sec = (title, list) => {
      if (!list.length) return;
      L.push('## ' + title);
      for (const v of list) {
        const f = byId.get(v.id);
        const tags = [v.proof, '事象: ' + v.event, '実害: ' + v.harm];
        if (v.contract_unknown) tags.push('契約不明');
        if (v.origin === 'new') tags.push('重要度: ' + v.severity + (open(v) && v.severity === 'Nit' ? '（未証明・契約不明）' : ''));
        L.push('- #' + v.id + ' ' + v.location + '（' + tags.join('、') + '）' + (f ? ' — ' + firstSentence(f.summary) : ''));
        L.push('  根拠: ' + v.note);
      }
      L.push('');
    };
    const rv = verdicts.filter(v => v.origin !== 'new');
    sec('証明された Important（直す対象）', rv.filter(v => v.severity === 'Important'));
    sec('Important（実害未証明・実行環境。直す対象。実害は未証明と明記する）', rv.filter(v => v.severity === 'Important-env'));
    sec('未証明・契約不明（人の判断が必要）', rv.filter(v => v.severity === 'Nit' && open(v)));
    sec('Nit（見送ってよい）', rv.filter(v => v.severity === 'Nit' && !open(v)));
    sec('検証中に見つかった別の問題', verdicts.filter(v => v.origin === 'new'));
  } else {
    L.push('[slop-verify] 直前の /code-review の指摘 ' + findings.length + ' 件の検証は、完了しませんでした（状態: ' + run.status
      + (run.error ? '、' + String(run.error).split('\n')[0] : '') + '）。');
    L.push('以下はレビューの指摘そのもので、未検証です。', '', '```json', JSON.stringify(findings, null, 2), '```', '');
  }
  L.push('検証の記録: ' + run.out + '/report.md');
  return L.join('\n') + '\n';
}

async function main() {
  const a = parseArgs(process.argv.slice(2));
  const repo = slash(git(path.resolve(a.repo), ['rev-parse', '--show-toplevel']));
  const profile = loadProfile(a.profile);
  const id = a['run-id'] || newRunId();
  const out = slash(path.resolve(a.out || path.join(profile.tmpRoot, 'slop-verify-runs', id)));
  const wt = slash(path.join(profile.tmpRoot, 'slop-verify-' + id));
  const outRel = 'slop-exp';
  const run = { runId: id, startedAt: new Date().toISOString(), repo, worktree: wt, out, args: a, status: 'started', checks: {} };
  const saveRun = () => fs.writeFileSync(path.join(out, 'run.json'), JSON.stringify(run, null, 2) + '\n');
  fs.mkdirSync(path.join(out, 'raw'), { recursive: true });
  let findings = [];
  let verdicts = null;
  let keep = !!a.keep;
  let wtMade = false;
  const t0 = Date.now();
  try {
    // 1. Findings.
    let input;
    if (a.findings === '-') {
      input = fs.readFileSync(0, 'utf8');
      fs.writeFileSync(path.join(out, 'input.txt'), input);
    } else input = fs.readFileSync(a.findings, 'utf8');
    findings = parseFindings(input);
    const reviewIds = findings.map(f => f.id);
    fs.writeFileSync(path.join(out, 'findings.json'), JSON.stringify(findings, null, 2) + '\n');

    // 2. Code state.
    run.baseCommit = git(repo, ['rev-parse', a.rev + '^{commit}']);
    run.commit = a.snapshot ? snapshotCommit(repo) : run.baseCommit;
    run.snapshot = !!a.snapshot;
    saveRun();

    // 3. Throwaway worktree (detached, outside the repo).
    git(repo, ['worktree', 'add', '--detach', wt, run.commit]);
    wtMade = true;
    if (profile.submodules) git(wt, ['submodule', 'update', '--init']);

    // 4. Python environment.
    const lock = profile.python.lockFiles || [];
    const lockDiff = lock.length ? git(repo, ['diff', '--stat', run.commit, '--', ...lock]) : '';
    let venv = a.venv;
    if (venv === 'auto') {
      if (lockDiff) throw new Error('the lock files differ between the code under test and ' + repo
        + ' (whose .venv would be reused):\n' + lockDiff + '\nrerun with --venv reuse or --venv sync');
      venv = 'reuse';
    }
    if (venv === 'sync') {
      const r = spawnSync('uv', ['sync'], { cwd: wt, windowsHide: true, encoding: 'utf8', maxBuffer: 1 << 28 });
      fs.writeFileSync(path.join(out, 'raw', 'uv-sync.txt'), (r.stdout || '') + (r.stderr || ''));
      if (r.status !== 0) throw new Error('uv sync failed; see raw/uv-sync.txt');
    }
    const vars = { repo, worktree: wt };
    let python = slash(fill(profile.python[venv], vars));
    const pythonpath = slash(fill(profile.python.pythonpath, vars));
    run.python = { venv, python, pythonpath, lockDiff };
    if (!fs.existsSync(python) && venv === 'reuse' && profile.python.fallback) {
      python = slash(profile.python.fallback);
      Object.assign(run.python, { python, fallback: true,
        warning: 'no .venv in ' + repo + '; used the fallback interpreter, whose packages were not checked against this lock file' });
    }
    if (!fs.existsSync(python)) throw new Error('python not found: ' + python);

    // 5. Prompt.
    run.policyPath = slash(a.policy ? path.resolve(a.policy) : path.join(ROOT, 'policy', 'REVIEW.md'));
    const policy = fs.readFileSync(run.policyPath, 'utf8');
    run.policy = policy.split('\n')[0].replace(/^#\s*/, '');
    const template = fs.readFileSync(path.join(ROOT, 'templates', 'wrapper.md'), 'utf8');
    run.wrapper = template.split('\n')[0].replace(/^#\s*/, '');
    const vals = {
      WORKTREE: wt, OUTDIR: wt + '/' + outRel, COMMIT: run.commit, PYTHON: python, PYTHONPATH: pythonpath,
      PROFILE_RULES: (profile.rules || []).map(r => '- ' + r).join('\n'),
      NEXT_ID: String(Math.max(...reviewIds) + 1), POLICY: policy.trim(), SCOPE: a.scope,
      FINDINGS: JSON.stringify(findings, null, 2),
    };
    const prompt = template.replace(/\{\{(\w+)\}\}/g, (m, k) => (k in vals ? vals[k] : m));
    fs.writeFileSync(path.join(out, 'prompt.md'), prompt);
    run.status = 'verifying';
    saveRun();

    if (a['dry-run']) { run.status = 'dry-run'; return; }

    // 6. Verifier.
    const env = { ...process.env, CLAUDE_CODE_DISABLE_AUTO_MEMORY: '1', SLOP_VERIFY_CHILD: '1', PYTHONDONTWRITEBYTECODE: '1' };
    delete env.CLAUDECODE;
    const args = ['-p', '--model', a.model, '--effort', a.effort, '--permission-mode', 'auto',
      '--output-format', 'json', '--max-budget-usd', String(a.budget)];
    run.claudeArgs = args;
    const outFd = fs.openSync(path.join(out, 'raw', 'claude.json'), 'w');
    const errFd = fs.openSync(path.join(out, 'raw', 'claude.stderr.txt'), 'w');
    const cmd = process.env.SLOP_VERIFY_CLAUDE_CMD ? JSON.parse(process.env.SLOP_VERIFY_CLAUDE_CMD) : ['claude'];
    const child = spawn(cmd[0], [...cmd.slice(1), ...args], { cwd: wt, env, stdio: ['pipe', outFd, errFd], windowsHide: true });
    child.stdin.end(prompt);
    const vStart = Date.now();
    const idleMs = Number(a['idle-min']) * 60000;
    const maxMs = Number(a['max-min']) * 60000;
    const work0 = path.join(wt, outRel);
    const stopTree = () => {
      if (process.platform === 'win32') spawnSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true });
      else child.kill('SIGKILL');
    };
    const dog = setInterval(() => {
      const now = Date.now();
      if (now - vStart > maxMs) {
        run.watchdog = { kind: 'max', reason: '検証役が ' + a['max-min'] + ' 分を過ぎても終わらなかったので止めた。' };
        clearInterval(dog); stopTree(); return;
      }
      const files = ['verdicts.json', 'report.md'].map(f => path.join(work0, f));
      if (!files.every(f => fs.existsSync(f))) return;
      const last = Math.max(...files.map(f => fs.statSync(f).mtimeMs));
      if (now - last > idleMs) {
        run.watchdog = { kind: 'idle', reason: '検証役は判定と報告書を書き終えたが、' + a['idle-min'] + ' 分たってもプロセスが終わらなかったので止めた（費用の記録は取れていない）。' };
        clearInterval(dog); stopTree();
      }
    }, Math.min(30000, Math.max(1000, idleMs / 4)));
    run.claudeExit = await new Promise((res, rej) => { child.on('error', rej); child.on('close', res); });
    clearInterval(dog);
    fs.closeSync(outFd); fs.closeSync(errFd);
    try {
      const r = JSON.parse(fs.readFileSync(path.join(out, 'raw', 'claude.json'), 'utf8'));
      Object.assign(run, { costUsd: r.total_cost_usd, numTurns: r.num_turns, isError: r.is_error, subtype: r.subtype, sessionId: r.session_id });
      run.finalText = r.result;
    } catch (e) { run.checks.claudeJson = 'unreadable: ' + e.message; }

    // 7. Checks and collection.
    run.checks.head = git(wt, ['rev-parse', 'HEAD']) === run.commit;
    const status = git(wt, ['status', '--porcelain', '--untracked-files=all']).split('\n').filter(Boolean);
    run.checks.changedOutsideOutdir = status.filter(l => !l.slice(3).startsWith(outRel + '/'));
    const work = path.join(wt, outRel);
    if (fs.existsSync(work)) fs.cpSync(work, path.join(out, 'work'), { recursive: true });
    for (const f of ['report.md', 'verdicts.json']) {
      if (fs.existsSync(path.join(work, f))) fs.copyFileSync(path.join(work, f), path.join(out, f));
    }
    try { verdicts = JSON.parse(fs.readFileSync(path.join(out, 'verdicts.json'), 'utf8')); }
    catch { try { verdicts = parseFindings(run.finalText || ''); run.checks.verdictsFrom = 'final answer'; } catch { verdicts = null; } }
    const v = validateVerdicts(verdicts, reviewIds);
    run.checks.verdictProblems = v.problems;
    run.checks.missingIds = v.missing;
    const exitedWell = (run.claudeExit === 0 && !run.isError) || (run.watchdog && run.watchdog.kind === 'idle');
    const ok = exitedWell && run.checks.head && run.checks.changedOutsideOutdir.length === 0
      && verdicts && v.problems.length === 0 && v.missing.length === 0;
    run.status = ok ? 'ok' : 'invalid';
    if (!ok) keep = true;
    if (Array.isArray(verdicts)) {
      const count = s => verdicts.filter(x => x.severity === s).length;
      run.summary = { Important: count('Important'), 'Important-env': count('Important-env'), Nit: count('Nit'),
        new: verdicts.filter(x => x.origin === 'new').length };
    } else verdicts = null;
  } catch (e) {
    run.status = 'failed';
    run.error = String(e && e.stack || e);
    keep = true;
  } finally {
    run.durationMin = +((Date.now() - t0) / 60000).toFixed(1);
    run.finishedAt = new Date().toISOString();
    if (wtMade) {
      if (keep) run.keptWorktree = wt;
      else {
        git(repo, ['worktree', 'remove', '--force', wt], { allowFail: true });
        git(repo, ['worktree', 'prune'], { allowFail: true });
      }
    }
    // delivery.md first: a reader that sees a finished run.json finds it in place.
    if (run.status !== 'dry-run') {
      try { fs.writeFileSync(path.join(out, 'delivery.md'), composeDelivery(run, findings, verdicts)); }
      catch (e) { run.deliveryError = String(e && e.stack || e); }
    }
    saveRun();
    console.log(JSON.stringify({ status: run.status, out, summary: run.summary, costUsd: run.costUsd,
      durationMin: run.durationMin, checks: run.checks, error: run.error, keptWorktree: run.keptWorktree }, null, 2));
  }
}

main().catch(e => { console.error(e); process.exit(1); });
