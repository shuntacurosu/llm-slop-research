import type { Register } from 'claude-code'
import type { VerifyRun } from '../types'

// slop-verify mod
//
// 1. skill.prompt (code-review) -> remember the skill text
// 2. turn.start of a subagent whose text is that skill text -> it is the reviewer
// 3. turn.complete of the reviewer -> keep e.answer (all findings, nits included)
// 4. agent.report of the reviewer -> start the runner detached, and hand the
//    parent a notice with no findings in it instead of the review's report
// 5. every 30 s (started at session.start): when a run has finished, submit
//    its delivery.md as a new prompt

const RUNS = { plugin: 'slop-verify', key: 'runs' } as const
const POLL_MS = 30_000
const LATE_MS = 60 * 60 * 1000

const skillTexts = new Set<string>()
const reviewers = new Set<string>()
const answers = new Map<string, string>()
const inFlight = new Set<string>()

function parseFindings(text: string): Array<Record<string, unknown>> {
  const blocks = [...text.matchAll(/```(?:json)?[ \t]*\r?\n([\s\S]*?)\r?\n```/g)]
  for (const m of blocks) {
    try {
      const v = JSON.parse(m[1] ?? '')
      if (Array.isArray(v)) return v
    } catch { /* not this block */ }
  }
  try {
    const v = JSON.parse(text.trim())
    if (Array.isArray(v)) return v
  } catch { /* none */ }
  return []
}

function notice(findings: Array<Record<string, unknown>>, out: string): string {
  const by = (s: string) => findings.filter(f => f.severity === s).length
  return [
    `[slop-verify] /code-review は終わりました。指摘 ${findings.length} 件（important ${by('important')}、nit ${by('nit')}、pre_existing ${by('pre_existing')}）は、実行できる検証役が事象と実害を検証しています（20 分ほど）。`,
    '検証済みの報告は、終わりしだい新しいメッセージで届きます。それまで、このレビューの指摘への対応は始めないでください。',
    `検証の記録: ${out}`,
  ].join('\n')
}

function fallbackText(run: VerifyRun, why: string, findingsJson: string): string {
  return [
    `[slop-verify] /code-review の指摘 ${run.count} 件の検証は、完了しませんでした（${why}）。`,
    '以下はレビューの指摘そのもので、未検証です。',
    '',
    '```json',
    findingsJson.trim(),
    '```',
    '',
    `検証の記録: ${run.out}`,
  ].join('\n')
}

// The runner runs as this session's child for as long as its loop is read.
// If it cannot start or stops before it has finished, write a failed run.json
// and a delivery with the review's own findings, so the poller hands them back.
function startRunner($: any, argv: string[], answer: string, out: string, count: number) {
  void (async () => {
    let why = ''
    try {
      for await (const _piece of $.process.spawn({ argv, input: answer })) { /* the runner reports through run.json */ }
    } catch (err) {
      why = `起動できなかった: ${String(err)}`
    }
    let status: string | undefined
    try { status = JSON.parse(await $.fs.read(`${out}/run.json`)).status } catch { status = undefined }
    if (status === 'ok' || status === 'invalid' || status === 'failed') return
    const run: VerifyRun = { runId: '', out, agentId: '', startedAt: 0, count, delivered: false }
    await $.fs.write(`${out}/delivery.md`, fallbackText(run, why || 'ランナーが途中で止まった', answer))
    await $.fs.write(`${out}/run.json`, JSON.stringify({ status: 'failed', error: why || 'runner stopped before it finished' }, null, 2))
  })()
}

function newRunId(now: number): string {
  const iso = new Date(now).toISOString()
  return iso.slice(0, 10).replaceAll('-', '') + '-' + iso.slice(11, 19).replaceAll(':', '') + '-' + Math.random().toString(16).slice(2, 6)
}

async function deliver($: any, run: VerifyRun, text: string): Promise<boolean> {
  const res = await $.prompt.submit({ text })
  return !(res && typeof res === 'object' && 'drop' in res)
}

async function poll($: any) {
  const held = await $.state.get(RUNS)
  const runs: VerifyRun[] = held.value ?? []
  const now = await $.clock.now()
  let changed = false
  for (const run of runs) {
    if (run.delivered || inFlight.has(run.runId)) continue
    let status: string | undefined
    try { status = JSON.parse(await $.fs.read(`${run.out}/run.json`)).status } catch { status = undefined }
    const done = status === 'ok' || status === 'invalid' || status === 'failed'
    const late = now - run.startedAt > LATE_MS
    if (!done && !late) continue
    let text: string
    try {
      text = await $.fs.read(`${run.out}/delivery.md`)
    } catch {
      let findingsJson = '[]'
      try { findingsJson = await $.fs.read(`${run.out}/findings.json`) } catch { /* none */ }
      text = fallbackText(run, done ? `状態: ${status}` : '60 分を過ぎても終わらない', findingsJson)
    }
    inFlight.add(run.runId)
    try {
      if (await deliver($, run, text)) {
        run.delivered = true
        changed = true
        $.ui.toast(`slop-verify: 検証の結果を届けました（${status ?? '時間切れ'}）`)
      }
    } finally {
      inFlight.delete(run.runId)
    }
  }
  if (changed) await $.state.set(RUNS, runs, { ifVersion: held.version })
  const left = runs.filter(r => !r.delivered).length
  $.ui.status(left ? `検証中 ${left} 件` : undefined)
}

export const register: Register = (on) => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    if (!e.isInteractive) return started
    if ((await $.env.get('SLOP_VERIFY_CHILD')) === '1') return started
    $.clock.every(POLL_MS, () => { void poll($) })
    return started
  })

  on('skill.prompt', async ($, e, next) => {
    const r = await next(e)
    if (e.skill === 'code-review') skillTexts.add(e.text)
    return r
  })

  on('turn.start', async ($, e, next) => {
    const r = await next(e)
    if (e.agentId !== undefined && skillTexts.has(e.text)) {
      skillTexts.delete(e.text)
      reviewers.add(e.agentId)
    }
    return r
  })

  on('turn.complete', async ($, e, next) => {
    const r = await next(e)
    if (e.agentId !== undefined && reviewers.has(e.agentId) && e.reason === 'answer') {
      answers.set(e.agentId, e.answer)
    }
    return r
  })

  on('agent.report', async ($, e, next) => {
    const r = await next(e)
    const answer = answers.get(e.agentId)
    if (!reviewers.has(e.agentId) || answer === undefined || e.status !== 'completed') return r
    reviewers.delete(e.agentId)
    answers.delete(e.agentId)
    if ((await $.env.get('SLOP_VERIFY_OFF')) === '1') return r
    if ((await $.env.get('SLOP_VERIFY_CHILD')) === '1') return r
    const findings = parseFindings(answer)
    if (findings.length === 0) return r

    const policy = await $.env.get('SLOP_VERIFY_POLICY')
    const profile = (await $.env.get('SLOP_VERIFY_PROFILE')) ?? 'sionna'
    let tmpRoot = ''
    try { tmpRoot = JSON.parse(await $.fs.read(`${$.plugin.root}/profiles/${profile}.json`)).tmpRoot ?? '' } catch { tmpRoot = '' }
    if (tmpRoot === '') {
      $.ui.toast('slop-verify: profile を読めなかったので、レビューの報告をそのまま渡します')
      return r
    }
    const startedAt = await $.clock.now()
    const runId = newRunId(startedAt)
    const out = `${tmpRoot}/slop-verify-runs/${runId}`
    const argv = [
      'node', `${$.plugin.root}/bin/verify-findings.mjs`, '--snapshot',
      '--repo', '.', '--findings', '-', '--profile', profile, '--out', out, '--run-id', runId,
      '--scope', '直前の /code-review が見た範囲（このコミットは、レビュー終了時の作業ツリーを写したもの）',
      ...(policy ? ['--policy', policy] : []),
    ]
    startRunner($, argv, answer, out, findings.length)
    const launched = { runId, out }

    const held = await $.state.get(RUNS)
    const runs: VerifyRun[] = [...(held.value ?? [])]
    runs.push({ runId: launched.runId, out: launched.out, agentId: e.agentId, startedAt, count: findings.length, delivered: false })
    await $.state.set(RUNS, runs)
    $.ui.status(`検証中 ${runs.filter(x => !x.delivered).length} 件`)
    return { text: notice(findings, launched.out) }
  }).catch(($, e, next) => next(e))
}
