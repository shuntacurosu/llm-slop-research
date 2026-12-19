#!/usr/bin/env node
// Prototype (E8, Linux): bash version of slop-verify's sandbox-exec.mjs.
// Usage: node sandbox-exec-bash.mjs --spec <sandbox.json> [--timeout-ms <ms>] [--log <commands.jsonl>]  (command on stdin)
// sandbox.json: { cwd, shell?, rw: [], ro: [], deny: [], env: {}, cmdDir, envAllow?: [] , tmp?: 'private'|'host' }
import fs from 'node:fs';
import path from 'node:path';

const MAX_INLINE = 30000;
const TIMEOUT_MARK = '__slop_verify_timeout__';
// Kill every process whose argv mentions this run's id (the inner bwrap is pid 1 of the sandbox: killing it ends the namespace).
function killById(id) {
  let n = 0;
  for (const p of fs.readdirSync('/proc')) {
    if (!/^\d+$/.test(p) || Number(p) === process.pid) continue;
    let cl = ''; try { cl = fs.readFileSync('/proc/' + p + '/cmdline', 'utf8'); } catch { continue; }
    if (cl.includes(id)) { try { process.kill(Number(p), 'SIGKILL'); n++; } catch { /* gone */ } }
  }
  return n;
}
function parseArgs(argv) {
  const a = {};
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--probe') { a.probe = true; continue; }
    if (!k.startsWith('--') || argv[i + 1] === undefined) throw new Error('bad argument: ' + k);
    a[k.slice(2)] = argv[++i];
  }
  return a;
}
async function sdk() {
  try { return await import('@microsoft/mxc-sdk'); }
  catch (e) { return { loadError: String(e && e.message || e) }; }
}
const sq = s => "'" + String(s).replace(/'/g, "'\\''") + "'";
function clip(text, file) {
  if (text.length <= MAX_INLINE) return { text };
  fs.writeFileSync(file, text);
  const half = MAX_INLINE / 2;
  return { text: text.slice(0, half) + '\n\n[slop-verify] 出力が長いので中ほどを省いた（' + text.length + ' 文字）。全文: ' + file + '\n\n' + text.slice(-half), file };
}
// Env passed into the sandbox: an allowlist, not the whole parent env (which may hold tokens).
const ENV_ALLOW = ['PATH', 'HOME', 'LANG', 'LC_ALL', 'TERM', 'USER', 'LOGNAME', 'SHELL', 'TZ', 'VIRTUAL_ENV'];

async function main() {
  const a = parseArgs(process.argv.slice(2));
  const m = await sdk();
  if (a.probe) {
    if (m.loadError) { console.log(JSON.stringify({ available: false, reason: m.loadError })); return 0; }
    const s = m.getPlatformSupport();
    // getPlatformSupport() only checks that bwrap exists and is new enough; in a default Docker container it
    // still says "supported" while bwrap cannot create namespaces. So try one real run.
    let trial = { ok: false };
    if (s.isSupported) {
      const cfg = m.createConfigFromPolicy({ version: '0.8.0-alpha', filesystem: { readonlyPaths: [], readwritePaths: [] }, timeoutMs: 10000 });
      cfg.process.commandLine = 'true'; cfg.process.cwd = '/';
      const c = m.spawnSandboxFromConfig(cfg, { usePty: false });
      let e = ''; c.stdout?.resume(); c.stderr?.on('data', d => { e += d; });
      const code = await new Promise(r => { c.on('close', r); c.on('error', x => { e += String(x); r(-1); }); });
      trial = { ok: code === 0, code, stderr: e.trim().slice(0, 500) || undefined };
    }
    const ok = !!s.isSupported && trial.ok;
    console.log(JSON.stringify({ available: ok, reason: s.reason || (s.isSupported && !trial.ok ? 'trial run failed: ' + (trial.stderr || 'exit ' + trial.code) : undefined), methods: s.availableMethods, tier: s.isolationTier }));
    return 0;
  }
  if (!a.spec) throw new Error('--spec is required');
  const spec = JSON.parse(fs.readFileSync(a.spec, 'utf8'));
  const command = fs.readFileSync(0, 'utf8');
  const timeoutMs = Math.max(1000, Number(a['timeout-ms'] || 120000));
  const support = m.loadError ? { isSupported: false } : m.getPlatformSupport();
  if (!support.isSupported) { console.log(JSON.stringify({ unavailable: m.loadError || support.reason || 'MXC is not supported here' })); return 3; }

  const id = Date.now().toString(36) + '-' + Math.random().toString(16).slice(2, 6);
  fs.mkdirSync(spec.cmdDir, { recursive: true });
  const sh = path.join(spec.cmdDir, id + '.sh');
  const prelude = ['cd -- ' + sq(spec.cwd) + ' || exit 125', ''].join('\n');
  fs.writeFileSync(sh, prelude + command.replace(/\r\n/g, '\n') + '\n');
  const shell = spec.shell || '/bin/bash';
  // bwrap's init (pid 1 of the sandbox) waits for every process, and MXC 0.8.0's timeout kills only the
  // outer bwrap, so the command would run on. The wrapper is the sandbox's first process (exec): it runs the
  // command, then kills whatever is left (kill -1 spares itself and pid 1); its timer does the same at the limit.
  const run = path.join(spec.cmdDir, id + '.run.sh');
  const innerSec = Math.max(1, Math.floor(timeoutMs / 1000));
  fs.writeFileSync(run, [
    '"$1" --noprofile --norc "$2" &',
    'main=$!',
    '( sleep "$3"; echo ' + TIMEOUT_MARK + ' >&2; kill -KILL -1 ) 2>/dev/null &',
    'wait "$main"; rc=$?',
    'kill -KILL -1 2>/dev/null',
    'exit "$rc"', ''].join('\n'));
  // lxc-exec runs: bwrap ... -- sh -c "<commandLine>"
  const commandLine = 'exec ' + sq(shell) + ' --noprofile --norc ' + sq(run) + ' ' + sq(shell) + ' ' + sq(sh) + ' ' + innerSec;

  const tools = m.getAvailableToolsPolicy(process.env);
  // Linux: getTemporaryFilesPolicy() returns the whole /tmp. Leave it out so bwrap's private tmpfs /tmp is used.
  const temp = spec.tmp === 'host' ? m.getTemporaryFilesPolicy() : { readwritePaths: [] };
  const config = m.createConfigFromPolicy({
    version: '0.8.0-alpha',
    filesystem: {
      readonlyPaths: [...tools.readonlyPaths, ...(spec.ro || []), spec.cmdDir],
      readwritePaths: [...temp.readwritePaths, ...(spec.rw || [])],
      deniedPaths: spec.deny || [],
    },
    timeoutMs: timeoutMs + 5000,   // the wrapper's timer fires first
  });
  config.process.commandLine = commandLine;
  config.process.cwd = spec.cwd;
  const allow = spec.envAllow || ENV_ALLOW;
  const baseEnv = Object.fromEntries(Object.entries(process.env).filter(([k]) => allow.includes(k)));
  config.process.env = Object.entries({ ...baseEnv, NO_COLOR: '1', ...(spec.env || {}) }).map(([k, v]) => k + '=' + v);

  const t0 = Date.now();
  const child = m.spawnSandboxFromConfig(config, { usePty: false });
  const out = [], err = [];
  child.stdout?.on('data', d => out.push(Buffer.from(d)));
  child.stderr?.on('data', d => err.push(Buffer.from(d)));
  let timedOut = false, killed = 0;
  // lxc-exec has exited (normally or on its own timeout): whatever still holds the pipes is left over.
  child.on('exit', () => setTimeout(() => { killed += killById(id); }, 500));
  const guard = setTimeout(() => { timedOut = true; killed += killById(id); try { child.kill('SIGKILL'); } catch { /* gone */ } }, timeoutMs + 15000);
  const code = await new Promise(res => { child.on('close', (c, sig) => res(c ?? (sig ? 128 : -1))); child.on('error', e => { err.push(Buffer.from(String(e))); res(-1); }); });
  clearTimeout(guard);
  const ms = Date.now() - t0;
  if (ms >= timeoutMs) timedOut = true;
  const stdout = Buffer.concat(out).toString('utf8');
  let stderr = Buffer.concat(err).toString('utf8');
  if (stderr.includes(TIMEOUT_MARK)) { timedOut = true; stderr = stderr.split(TIMEOUT_MARK + '\n').join(''); }
  if (timedOut) stderr += '\n[slop-verify] ' + timeoutMs + ' ミリ秒で打ち切った（timeout を大きくするか、処理を分けてください。最大 540000）。';
  const so = clip(stdout, path.join(spec.cmdDir, id + '.stdout.txt'));
  const se = clip(stderr, path.join(spec.cmdDir, id + '.stderr.txt'));
  const res = { code, stdout: so.text, stderr: se.text, timedOut, ms, id, ...(killed ? { killedLeftovers: killed } : {}) };
  if (a.log) {
    fs.mkdirSync(path.dirname(a.log), { recursive: true });
    fs.appendFileSync(a.log, JSON.stringify({ t: new Date().toISOString(), id, code, ms, timedOut, stdoutChars: stdout.length, stderrChars: stderr.length, command: command.slice(0, 4000) }) + '\n');
  }
  console.log(JSON.stringify(res));
  return 0;
}
main().then(c => process.exit(c), e => { console.error(String(e && e.stack || e)); process.exit(2); });
