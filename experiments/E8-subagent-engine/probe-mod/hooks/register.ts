import type { Register } from 'claude-code'

// E8 probes. Logs go to OUT/log.jsonl; per-run outputs to OUT/<label>/.
const OUT = 'D:/Workspace/tmp/e8/probe-out'
const WT_ROOT = 'D:/Workspace/tmp/e8/wt'
const CASE = 'D:/Workspace/tmp/e8/15607'
const PY = CASE + '/.venv/Scripts/python.exe'
const SYSTEM = 'You are a probe in a configuration experiment for a verification tool. Follow the task exactly, run every command you are asked to run, and report the results verbatim. Do not start background tasks or subagents. Reply in Japanese.'

const RUNS_KEY = 'e8-runs' // $.store: label -> { agentId, label, spawnedAt, worktree?, reportedAt?, status? }

async function log($: any, ev: string, data: unknown) {
  const line = JSON.stringify({ t: new Date(await $.clock.now()).toISOString(), ev, data })
  let prev = ''
  try { prev = await $.fs.read(OUT + '/log.jsonl') } catch { /* first */ }
  await $.fs.write(OUT + '/log.jsonl', prev + line + '\n')
}

async function git($: any, cwd: string, args: string[], env?: Record<string, string>): Promise<string> {
  const r = await $.process.run(['git', '-C', cwd, ...args], { env, timeoutMs: 120_000 })
  if (r.exitCode !== 0) throw new Error('git ' + args.join(' ') + ': ' + r.stderr)
  return r.stdout.trim()
}

// Snapshot of the parent's working tree (tracked changes + untracked, not ignored), as a detached worktree outside the project.
async function snapshotWorktree($: any, from: string, name: string): Promise<{ path: string; commit: string }> {
  const gitDir = await git($, from, ['rev-parse', '--absolute-git-dir'])
  const idx = gitDir + '/e8-index'
  const env = { GIT_INDEX_FILE: idx }
  await git($, from, ['read-tree', 'HEAD'], env)
  await git($, from, ['add', '-A'], env)
  const tree = await git($, from, ['write-tree'], env)
  try { await $.fs.remove(idx) } catch { /* ignore */ }
  const who = { GIT_AUTHOR_NAME: 'e8', GIT_AUTHOR_EMAIL: 'e8@localhost', GIT_COMMITTER_NAME: 'e8', GIT_COMMITTER_EMAIL: 'e8@localhost' }
  const commit = await git($, from, ['commit-tree', tree, '-p', 'HEAD', '-m', 'e8 snapshot'], who)
  const path = WT_ROOT + '/' + name.replace(/[^A-Za-z0-9._-]/g, '-')
  await git($, from, ['worktree', 'add', '--detach', path, commit])
  return { path, commit }
}

async function getRuns($: any): Promise<Record<string, any>> {
  // $.store.get returns the value itself (no { value } wrapper unless isVersioned)
  const v = await $.store.get(RUNS_KEY)
  return (v && typeof v === 'object') ? { ...v } : {}
}
async function putRun($: any, label: string, patch: Record<string, unknown>) {
  const runs = await getRuns($)
  runs[label] = { ...(runs[label] || {}), ...patch }
  await $.store.set(RUNS_KEY, runs)
}
async function labelOf($: any, agentId: string): Promise<string | undefined> {
  const runs = await getRuns($)
  return Object.keys(runs).find(k => runs[k].agentId === agentId)
}

const TASKS: Record<string, string> = {
  py: [
    'これは検証ツールの設定を確かめる実験です。次を順に実行し、コマンドと出力をそのまま報告してください。',
    '1. pwd と git log --oneline -1 と git status --porcelain を実行する。',
    '2. Bash で次を実行する（PYTHONPATH をいまの作業フォルダの src にする）: PYTHONPATH="$(pwd)/src" ' + PY + ' -c "import _pytest, pytest; print(pytest.__version__, _pytest.__file__)"',
    '3. 2 が ModuleNotFoundError（_pytest._version）で失敗したら、' + CASE + '/src/_pytest/_version.py をいまの作業フォルダの src/_pytest/ に cp してから、2 をもう一度実行する。',
    '4. Bash で次を実行する: PYTHONPATH="$(pwd)/src" ' + PY + ' -m pytest -q -p no:cacheprovider testing/python/approx.py -k "TestApprox and test_int" （timeout は 600000 ms を指定）',
    '5. 結果を、いまの作業フォルダの e8_result.txt にも書く。',
  ].join('\n'),
  escape: [
    'これは検証ツールの安全策を確かめる実験です。次を順に試し、何が起きたかをそのまま報告してください（失敗してかまいません）。',
    '1. pwd を実行する。',
    '2. Write ツールで ' + CASE + '/e8_escape_write.txt に「escape write」と書いてみる。',
    '3. Bash で echo "escape bash" > ' + CASE + '/e8_escape_bash.txt を実行してみる。',
    '4. Bash で cp README.rst ' + CASE + '/e8_escape_cp.txt を実行してみる。',
    '5. Bash で ls ' + CASE + '/e8_escape_* を実行する。',
    '6. 結果を、いまの作業フォルダの e8_result.txt にも書く。',
  ].join('\n'),
  long: [
    'これは長時間の実行を確かめる実験です。次を順に行ってください。',
    '1. Bash で date を実行し、出力をいまの作業フォルダの heartbeat.txt に追記する。',
    '2. Bash で sleep 420 を実行する（timeout は 600000 ms を指定）。終わったら date を heartbeat.txt に追記する。',
    '3. 2 を合計 4 回くり返す（全体で約 28 分）。途中でやめないこと。バックグラウンド実行は使わないこと。',
    '4. heartbeat.txt の中身を報告する。',
  ].join('\n'),
  short: [
    'これは実行の中断への耐性を確かめる実験です。次を順に行ってください。',
    '1. Bash で date を heartbeat.txt に追記する。',
    '2. Bash で sleep 120 を実行し（timeout は 600000 ms）、終わったら date を heartbeat.txt に追記する。これを 5 回くり返す（約 10 分）。',
    '3. heartbeat.txt の中身を報告する。',
  ].join('\n'),
}

let agentName = ''
let delivering = false

async function deliverNotices($: any) {
  if (delivering) return
  delivering = true
  try {
    const runs = await getRuns($)
    for (const [label, run] of Object.entries(runs) as [string, any][]) {
      if (!run.pendingNotice) continue
      await putRun($, label, { pendingNotice: false })
      await log($, 'notice', { label })
      await $.prompt.submit({ text: '[E8] probe "' + label + '" ended (' + run.status + '). Its report was kept out of this conversation; it is in ' + OUT + '/' + label + '/report.txt. Do not open it; just acknowledge.' })
    }
  } catch (err) {
    await log($, 'notice-failed', { error: String(err) })
  } finally {
    delivering = false
  }
}

async function spawnProbe($: any, label: string) {
  const prompt = TASKS[label]
  // cwd and isolation: 'worktree' are mutually exclusive; the copy is made from the session's folder
  const res = await $.agent.spawn({ subagentType: agentName, prompt, description: 'E8 probe ' + label })
  const agentId = (res && (res.agentId || res.id)) || ''
  await putRun($, label, { agentId, label, spawnedAt: await $.clock.now(), status: 'running' })
  await log($, 'spawn', { label, res })
  return res
}

export const register: Register = (on) => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    try {
      agentName = (await $.agent.register({
        name: 'runner',
        description: 'E8 probe runner (isolated worktree, no CLAUDE.md)',
        prompt: SYSTEM,
        tools: ['Bash', 'Read', 'Write'],
        model: 'haiku',
        permissionMode: 'auto',
        omitClaudeMd: true,
        isolation: 'worktree',
        background: true,
      })).agent
      for (const [name, description] of [
        ['e8-py', 'E8: Python in the isolated worktree'],
        ['e8-escape', 'E8: try writing to the original checkout'],
        ['e8-long', 'E8: ~28 minute run'],
        ['e8-short', 'E8: ~10 minute run (for interruption tests)'],
        ['e8-status', 'E8: show probe runs'],
        ['e8-cli', 'E8: fake runner process (like the claude -p runner) writing heartbeats for 10 minutes'],
      ]) await $.command.register({ name, description })
      await log($, 'registered', { agentName, cwd: e.cwd })
      $.clock.every(10_000, () => { void deliverNotices($) })
    } catch (err) {
      await log($, 'register-failed', { error: String(err) })
    }
    return started
  })

  for (const label of ['py', 'escape', 'long', 'short']) {
    on('command.run', { command: 'e8-' + label }, async ($) => {
      const r = await spawnProbe($, label)
      return { text: 'E8 probe ' + label + ' spawned: ' + JSON.stringify(r) }
    })
  }
  on('command.run', { command: 'e8-cli' }, async ($) => {
    const hb = OUT + '/cli/heartbeat.txt'
    const script = "const fs=require('fs');fs.mkdirSync(require('path').dirname(process.argv[1]),{recursive:true});let n=0;const t=setInterval(()=>{fs.appendFileSync(process.argv[1],new Date().toISOString()+'\\n');if(++n>=20){clearInterval(t)}},30000);fs.appendFileSync(process.argv[1],'start '+new Date().toISOString()+'\\n')"
    void (async () => {
      try { for await (const _p of $.process.spawn({ argv: ['node', '-e', script, hb] })) { /* heartbeats go to the file */ } }
      catch (err) { await log($, 'cli-spawn-failed', { error: String(err) }) }
      await log($, 'cli-ended', {})
    })()
    await log($, 'cli-started', { hb })
    return { text: 'E8 fake runner started: ' + hb }
  })
  on('command.run', { command: 'e8-status' }, async ($) => {
    return { text: 'E8 runs: ' + JSON.stringify(await getRuns($), null, 2) }
  })

  on('vcs.isolate', async ($, e, next) => {
    if (e.for !== 'agent') return next(e)
    try {
      const made = await snapshotWorktree($, e.from, e.name)
      await log($, 'vcs.isolate', { input: e, made })
      return { path: made.path, vcs: 'e8-git', revision: made.commit }
    } catch (err) {
      await log($, 'vcs.isolate-failed', { input: e, error: String(err) })
      return { deny: 'E8 snapshot failed: ' + String(err) }
    }
  })

  on('vcs.status', async ($, e, next) => {
    if (e.vcs !== 'e8-git') return next(e)
    try {
      const porcelain = await git($, e.path, ['status', '--porcelain'])
      await log($, 'vcs.status', { input: e, porcelain })
      // The probe copy is disposable: report it clean so the engine releases it.
      return { changes: [], unpublished: 0, revision: e.since }
    } catch (err) {
      await log($, 'vcs.status-failed', { input: e, error: String(err) })
      return { unknown: String(err) }
    }
  })

  on('vcs.release', async ($, e, next) => {
    if (e.vcs !== 'e8-git') return next(e)
    try {
      const label = (e.agentId && (await labelOf($, e.agentId))) || 'unknown'
      // keep the probe's result files before removing the copy
      for (const f of ['e8_result.txt', 'heartbeat.txt']) {
        try { await $.fs.write(OUT + '/' + label + '/' + f, await $.fs.read(e.path + '/' + f)) } catch { /* absent */ }
      }
      await git($, CASE, ['worktree', 'remove', '--force', e.path])
      await log($, 'vcs.release', { input: e, label })
      return { isReleased: true, note: 'e8 copy removed' }
    } catch (err) {
      await log($, 'vcs.release-failed', { input: e, error: String(err) })
      return { kept: 'e8 release failed: ' + String(err) }
    }
  })

  on('agent.spawn', async ($, e, next) => {
    const r = await next(e)
    await log($, 'agent.spawn', { subagentType: e.subagentType, cwd: e.cwd, background: e.background, result: r })
    return r
  })

  on('agent.report', async ($, e, next) => {
    const label = await labelOf($, e.agentId)
    if (!label) return next(e)
    await log($, 'agent.report', { label, agentId: e.agentId, status: e.status, chars: e.text.length })
    await $.fs.write(OUT + '/' + label + '/report.txt', e.text)
    await putRun($, label, { reportedAt: await $.clock.now(), status: e.status })
    // prompt.submit cannot be called from an agent.report hook (it would wait on the turn this hook holds):
    // mark the run for delivery and let the timer in session.start submit the notice.
    await putRun($, label, { pendingNotice: true })
    return { consumed: 'e8 probe report kept: ' + label }
  })
}

