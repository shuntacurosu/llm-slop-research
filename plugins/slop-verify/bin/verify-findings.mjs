#!/usr/bin/env node
// slop-verify: hand code-review findings to an execution-capable verifier
// (claude -p in a throwaway git worktree) and collect report.md + verdicts.json.
//
// Usage:
//   node verify-findings.mjs --repo <path> --findings <file> --scope <text>
//        [--rev <commit>] [--snapshot] [--profile <name|path>] [--out <dir>]
//        [--venv auto|reuse|sync] [--policy <path>] [--budget <usd>] [--model opus] [--effort xhigh]
//        [--keep] [--dry-run]

import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const slash = p => p.replace(/\\/g, '/');

function parseArgs(argv) {
  const a = { rev: 'HEAD', profile: 'sionna', budget: '40', model: 'opus', effort: 'xhigh', venv: 'auto' };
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
    encoding: 'utf8', maxBuffer: 1 << 28, env: { ...process.env, ...(opts.env || {}) },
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

function runId() {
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
  }
  const got = new Set(v.filter(x => x.origin === 'review').map(x => x.id));
  const missing = reviewIds.filter(i => !got.has(i));
  const extra = [...got].filter(i => !reviewIds.includes(i));
  if (extra.length) problems.push('review ids not in the input: ' + extra.join(', '));
  return { problems, missing };
}

async function main() {
  const a = parseArgs(process.argv.slice(2));
  const repo = slash(path.resolve(a.repo));
  const profile = loadProfile(a.profile);
  const id = runId();
  const out = slash(path.resolve(a.out || path.join(profile.tmpRoot, 'slop-verify-runs', id)));
  const wt = slash(path.join(profile.tmpRoot, 'slop-verify-' + id));
  const outRel = 'slop-exp';
  const run = { runId: id, startedAt: new Date().toISOString(), repo, worktree: wt, out, args: a, status: 'started', checks: {} };
  const saveRun = () => fs.writeFileSync(path.join(out, 'run.json'), JSON.stringify(run, null, 2) + '\n');
  fs.mkdirSync(path.join(out, 'raw'), { recursive: true });

  // 1. Findings.
  const findings = parseFindings(fs.readFileSync(a.findings, 'utf8'));
  const reviewIds = findings.map(f => f.id);
  fs.writeFileSync(path.join(out, 'findings.json'), JSON.stringify(findings, null, 2) + '\n');

  // 2. Code state.
  run.baseCommit = git(repo, ['rev-parse', a.rev + '^{commit}']);
  run.commit = a.snapshot ? snapshotCommit(repo) : run.baseCommit;
  run.snapshot = !!a.snapshot;
  saveRun();

  // 3. Throwaway worktree (detached, outside the repo).
  git(repo, ['worktree', 'add', '--detach', wt, run.commit]);
  let keep = !!a.keep;
  try {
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
      const r = spawnSync('uv', ['sync'], { cwd: wt, encoding: 'utf8', maxBuffer: 1 << 28 });
      fs.writeFileSync(path.join(out, 'raw', 'uv-sync.txt'), (r.stdout || '') + (r.stderr || ''));
      if (r.status !== 0) throw new Error('uv sync failed; see raw/uv-sync.txt');
    }
    const vars = { repo, worktree: wt };
    const python = slash(fill(profile.python[venv], vars));
    const pythonpath = slash(fill(profile.python.pythonpath, vars));
    if (!fs.existsSync(python)) throw new Error('python not found: ' + python);
    run.python = { venv, python, pythonpath, lockDiff };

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
    const t0 = Date.now();
    const child = spawn('claude', args, { cwd: wt, env, stdio: ['pipe', outFd, errFd] });
    child.stdin.end(prompt);
    run.claudeExit = await new Promise((res, rej) => { child.on('error', rej); child.on('close', res); });
    fs.closeSync(outFd); fs.closeSync(errFd);
    run.durationMin = +((Date.now() - t0) / 60000).toFixed(1);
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
    let verdicts;
    try { verdicts = JSON.parse(fs.readFileSync(path.join(out, 'verdicts.json'), 'utf8')); }
    catch { try { verdicts = parseFindings(run.finalText || ''); run.checks.verdictsFrom = 'final answer'; } catch { verdicts = null; } }
    const v = validateVerdicts(verdicts, reviewIds);
    run.checks.verdictProblems = v.problems;
    run.checks.missingIds = v.missing;
    const ok = run.claudeExit === 0 && !run.isError && run.checks.head && run.checks.changedOutsideOutdir.length === 0
      && verdicts && v.problems.length === 0 && v.missing.length === 0;
    run.status = ok ? 'ok' : 'invalid';
    if (!ok) keep = true;
    if (Array.isArray(verdicts)) {
      const count = s => verdicts.filter(x => x.severity === s).length;
      run.summary = { Important: count('Important'), 'Important-env': count('Important-env'), Nit: count('Nit'),
        new: verdicts.filter(x => x.origin === 'new').length };
    }
  } catch (e) {
    run.status = 'failed';
    run.error = String(e && e.stack || e);
    keep = true;
  } finally {
    run.finishedAt = new Date().toISOString();
    if (keep) run.keptWorktree = wt;
    else {
      git(repo, ['worktree', 'remove', '--force', wt], { allowFail: true });
      git(repo, ['worktree', 'prune'], { allowFail: true });
    }
    saveRun();
    console.log(JSON.stringify({ status: run.status, out, summary: run.summary, costUsd: run.costUsd,
      durationMin: run.durationMin, checks: run.checks, error: run.error, keptWorktree: run.keptWorktree }, null, 2));
  }
}

main().catch(e => { console.error(e); process.exit(1); });
