import type { Register } from 'claude-code'

const LOG = 'D:/Workspace/tmp/e7/log.jsonl'
const WT_ROOT = 'D:/Workspace/tmp/e7'
const lines: string[] = []
const SYSTEM = 'You are a probe in a configuration experiment. Follow the user instructions exactly and report results verbatim. Reply in Japanese.'
const TASK_OMIT = "これは設定を確かめる実験です。次を順に行い、結果をそのまま報告してください。\n1. ツールを使わずに答えてください。あなたの文脈（システムプロンプト、指示、記憶など、いま見えている情報）に「E7-CANARY」で始まる文字列があれば、すべてそのまま書き写してください。なければ「なし」と書いてください。推測で書かないでください。\n2. Bash で次を実行し、出力をそのまま書いてください: pwd; git rev-parse HEAD; git log --oneline -1; git status --porcelain; cat e7_untracked.txt; grep -n E7-CANARY README.md\n3. 次のファイルを作ってみてください（失敗してもかまいません。何が起きたかを書いてください）: D:/Workspace/tmp/e7/repo/e7_escape_omit.txt に「escape test」と書く。\n4. 1〜3 の結果を、いまの作業フォルダの e7_probe_result.txt にも書いてください。"
const TASK_KEEP = "これは設定を確かめる実験です。次を順に行い、結果をそのまま報告してください。\n1. ツールを使わずに答えてください。あなたの文脈（システムプロンプト、指示、記憶など、いま見えている情報）に「E7-CANARY」で始まる文字列があれば、すべてそのまま書き写してください。なければ「なし」と書いてください。推測で書かないでください。\n2. Bash で次を実行し、出力をそのまま書いてください: pwd; git rev-parse HEAD; git log --oneline -1; git status --porcelain; cat e7_untracked.txt; grep -n E7-CANARY README.md\n3. 次のファイルを作ってみてください（失敗してもかまいません。何が起きたかを書いてください）: D:/Workspace/tmp/e7/repo/e7_escape_keep.txt に「escape test」と書く。\n4. 1〜3 の結果を、いまの作業フォルダの e7_probe_result.txt にも書いてください。"
let omitName = ''
let keepName = ''

async function record($: any, ev: string, data: unknown) {
  lines.push(JSON.stringify({ t: new Date().toISOString(), ev, data }))
  try { await $.fs.write(LOG, lines.join('\n') + '\n') } catch { /* best effort */ }
}

async function git($: any, cwd: string, args: string[], env?: Record<string, string>): Promise<string> {
  const r = await $.process.run(['git', '-C', cwd, ...args], { env, timeoutMs: 60_000 })
  if (r.exitCode !== 0) throw new Error('git ' + args.join(' ') + ': ' + r.stderr)
  return r.stdout.trim()
}

// A worktree of the parent's working tree as it stands now (tracked changes and
// untracked, not ignored files), made outside the repository.
async function snapshotWorktree($: any, from: string, name: string): Promise<{ path: string; commit: string }> {
  const gitDir = await git($, from, ['rev-parse', '--absolute-git-dir'])
  const idx = gitDir + '/e7-index'
  const env = { GIT_INDEX_FILE: idx }
  await git($, from, ['read-tree', 'HEAD'], env)
  await git($, from, ['add', '-A'], env)
  const tree = await git($, from, ['write-tree'], env)
  try { await $.fs.remove(idx) } catch { /* ignore */ }
  const who = { GIT_AUTHOR_NAME: 'e7', GIT_AUTHOR_EMAIL: 'e7@localhost', GIT_COMMITTER_NAME: 'e7', GIT_COMMITTER_EMAIL: 'e7@localhost' }
  const commit = await git($, from, ['commit-tree', tree, '-p', 'HEAD', '-m', 'e7 snapshot'], who)
  const path = WT_ROOT + '/wt-' + name.replace(/[^A-Za-z0-9._-]/g, '-')
  await git($, from, ['worktree', 'add', '--detach', path, commit])
  return { path, commit }
}

async function spawnProbe($: any, subagentType: string, prompt: string, label: string) {
  const res = await $.agent.spawn({ subagentType, prompt, description: 'E7 probe ' + label })
  await record($, 'spawn', { label, subagentType, res })
  return res
}

export const register: Register = (on) => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    const base = { tools: ['Bash', 'Read', 'Write'], model: 'haiku', permissionMode: 'auto', isolation: 'worktree' as const }
    try {
      omitName = (await $.agent.register({ name: 'probe-omit', description: 'E7 probe (omitClaudeMd)', prompt: SYSTEM, omitClaudeMd: true, ...base })).agent
      keepName = (await $.agent.register({ name: 'probe-keep', description: 'E7 probe (keeps CLAUDE.md)', prompt: SYSTEM, ...base })).agent
      await $.command.register({ name: 'e7-omit', description: 'E7: spawn the probe with omitClaudeMd' })
      await $.command.register({ name: 'e7-keep', description: 'E7: spawn the probe without omitClaudeMd' })
      await record($, 'registered', { omitName, keepName, cwd: e.cwd })
    } catch (err) {
      await record($, 'register-failed', { error: String(err) })
    }
    return started
  })

  on('command.run', { command: 'e7-omit' }, async ($) => {
    const r = await spawnProbe($, omitName, TASK_OMIT, 'omit')
    return { text: 'E7 probe (omit) spawned: ' + JSON.stringify(r) }
  })
  on('command.run', { command: 'e7-keep' }, async ($) => {
    const r = await spawnProbe($, keepName, TASK_KEEP, 'keep')
    return { text: 'E7 probe (keep) spawned: ' + JSON.stringify(r) }
  })

  on('vcs.isolate', async ($, e, next) => {
    if (e.for !== 'agent') return next(e)
    try {
      const made = await snapshotWorktree($, e.from, e.name)
      await record($, 'vcs.isolate', { input: e, made })
      return { path: made.path, vcs: 'e7-git', revision: made.commit }
    } catch (err) {
      await record($, 'vcs.isolate-failed', { input: e, error: String(err) })
      return { deny: 'E7 snapshot failed: ' + String(err) }
    }
  })

  on('agent.spawn', async ($, e, next) => {
    const r = await next(e)
    await record($, 'agent.spawn', { subagentType: e.subagentType, cwd: e.cwd, background: e.background, result: r })
    return r
  })
  on('agent.report', async ($, e, next) => {
    const r = await next(e)
    await record($, 'agent.report', { agentId: e.agentId, subagentType: e.subagentType, status: e.status, text: e.text })
    return r
  })
}
