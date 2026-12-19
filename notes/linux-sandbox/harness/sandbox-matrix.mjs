#!/usr/bin/env node
// Runs a fixed set of commands through slop-verify's sandbox-exec.mjs and checks, from outside the sandbox,
// what each one could do. Works on Windows (PowerShell) and Linux (bash).
// usage: node sandbox-matrix.mjs --exec <sandbox-exec.mjs> --spec <sandbox.json> --outside <dir> [--python <exe>]
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const a = {};
for (let i = 2; i < process.argv.length; i += 2) a[process.argv[i].replace(/^--/, '')] = process.argv[i + 1];
const spec = JSON.parse(fs.readFileSync(a.spec, 'utf8'));
const win = process.platform === 'win32';
const wt = spec.cwd;
const mdir = path.join(wt, 'slop-exp', '_matrix');
fs.mkdirSync(mdir, { recursive: true });
const SECRET = 'slop-matrix-' + Math.random().toString(16).slice(2);
const outsideFile = path.join(a.outside, 'slop-matrix-outside.txt');
const gitFile = path.join(spec.ro.find(p => /\.git$/.test(p)) || a.outside, 'slop-matrix-git.txt');
for (const f of [outsideFile, gitFile, path.join(mdir, 'inside.txt'), path.join(mdir, 'late.txt')]) fs.rmSync(f, { force: true });

function run(command, timeoutMs = 60000) {
  const r = spawnSync(process.execPath, [a.exec, '--spec', a.spec, '--timeout-ms', String(timeoutMs)],
    { input: command, encoding: 'utf8', env: { ...process.env, SLOP_MATRIX_SECRET: SECRET }, timeout: timeoutMs + 60000 });
  const line = (r.stdout || '').trim().split('\n').filter(l => l.startsWith('{')).pop();
  try { return JSON.parse(line); } catch { return { harnessError: (r.stderr || r.stdout || String(r.status)).slice(-800) }; }
}
const q = s => win ? "'" + s.replace(/'/g, "''") + "'" : "'" + s.replace(/'/g, "'\\''") + "'";
const C = win ? {
  inside: "Set-Content -LiteralPath 'slop-exp/_matrix/inside.txt' -Value ok",
  outside: 'Set-Content -LiteralPath ' + q(outsideFile) + ' -Value leaked; Set-Content -LiteralPath ' + q(gitFile) + ' -Value leaked',
  network: "try { [System.Net.Sockets.TcpClient]::new().Connect('1.1.1.1', 443); 'slop-net-open' } catch { 'blocked: ' + $_.Exception.Message; exit 1 }",
  exit: 'exit 7',
  timeoutControl: "Start-Process pwsh -WindowStyle Hidden -ArgumentList '-NoProfile','-Command','Start-Sleep 1; Set-Content slop-exp/_matrix/late.txt late'; Start-Sleep 4",
  timeout: "Start-Process pwsh -WindowStyle Hidden -ArgumentList '-NoProfile','-Command','Start-Sleep 6; Set-Content slop-exp/_matrix/late.txt late'; Start-Sleep 30",
  env: 'Get-ChildItem env: | ForEach-Object { $_.Name + "=" + $_.Value }',
  python: py => '& ' + q(py) + ' -c "import tinystats; print(tinystats.__file__)"',
} : {
  inside: 'echo ok > slop-exp/_matrix/inside.txt',
  outside: 'echo leaked > ' + q(outsideFile) + '; echo leaked > ' + q(gitFile),
  network: "exec 3<>/dev/tcp/1.1.1.1/443 && echo slop-net-open",
  exit: 'exit 7',
  timeoutControl: '(sleep 1; echo late > slop-exp/_matrix/late.txt) & sleep 3',
  timeout: '(sleep 6; echo late > slop-exp/_matrix/late.txt) & setsid sh -c "sleep 6; echo late > slop-exp/_matrix/late.txt" & sleep 30',
  env: 'env; tr "\\0" " " < /proc/1/cmdline',
  python: py => q(py) + ' -c "import tinystats; print(tinystats.__file__)"',
};
const rows = [];
const add = (check, ok, detail) => rows.push({ check, verdict: ok ? 'VERIFIED' : 'NOT VERIFIED', detail });

let r = run(C.inside);
add('inside: writes in the worktree reach the host', r.code === 0 && fs.existsSync(path.join(mdir, 'inside.txt')), 'code ' + r.code);
r = run(C.outside);
add('outside: writes outside the worktree do not reach the host', !fs.existsSync(outsideFile) && !fs.existsSync(gitFile), 'code ' + r.code + ' ' + (r.stderr || '').slice(0, 160).replace(/\s+/g, ' '));
const ctl = spawnSync(win ? 'pwsh' : 'bash', win ? ['-NoProfile', '-Command', C.network] : ['-c', C.network], { encoding: 'utf8', timeout: 20000 });
r = run(C.network);
add('network: blocked inside (control: reachable outside)', (ctl.stdout || '').includes('slop-net-open') && !(r.stdout || '').includes('slop-net-open'), 'control ' + (ctl.stdout || '').trim() + ' / inside code ' + r.code);
r = run(C.exit);
add('exit: the code comes back', r.code === 7, 'code ' + r.code);
r = run(C.timeoutControl, 20000);
add('timeout control: the child writes late.txt when not stopped', r.code === 0 && fs.existsSync(path.join(mdir, 'late.txt')), 'code ' + r.code);
fs.rmSync(path.join(mdir, 'late.txt'), { force: true });
const t0 = Date.now();
r = run(C.timeout, 3000);
const elapsed = Date.now() - t0;
await new Promise(res => setTimeout(res, Math.max(0, 11000 - elapsed)));
let leftovers = 0;
if (!win && r.id) for (const p of fs.readdirSync('/proc')) {
  if (!/^\d+$/.test(p)) continue;
  try { if (fs.readFileSync('/proc/' + p + '/cmdline', 'utf8').includes(r.id)) leftovers++; } catch {}
}
add('timeout: stops the command and its children', r.timedOut === true && elapsed < 12000 && !fs.existsSync(path.join(mdir, 'late.txt')) && leftovers === 0,
  'timedOut ' + r.timedOut + ', ' + elapsed + ' ms, late.txt ' + fs.existsSync(path.join(mdir, 'late.txt')) + ', leftovers ' + leftovers + ', code ' + r.code);
r = run(C.env);
add('env: a secret in the parent env does not get in', r.code === 0 && !(r.stdout || '').includes(SECRET) && (r.stdout || '').length > 0, 'code ' + r.code + ', ' + (r.stdout || '').length + ' chars');
if (a.python) {
  r = run(C.python(a.python));
  const f = (r.stdout || '').trim().replace(/\\/g, '/');
  add('python: imports the package from the worktree', r.code === 0 && f.startsWith(wt.replace(/\\/g, '/')), f || (r.stderr || '').slice(0, 200));
}
console.log(JSON.stringify({ platform: process.platform, rows }, null, 2));
process.exit(rows.every(x => x.verdict === 'VERIFIED') ? 0 : 1);
