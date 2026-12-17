import type { Register } from 'claude-code'

// Observation only. Every hook passes the event on unchanged.
const LOG = '.slop-obs-log.jsonl'
const lines: string[] = []

async function record($: any, ev: string, data: unknown) {
  lines.push(JSON.stringify({ t: new Date().toISOString(), ev, data }))
  try { await $.fs.write(LOG, lines.join('\n') + '\n') } catch { /* observation only */ }
}

export const register: Register = (on) => {
  on('agent.spawn', async ($, e, next) => {
    const r = await next(e)
    await record($, 'agent.spawn', { input: e, result: r })
    return r
  })
  on('agent.report', async ($, e, next) => {
    const r = await next(e)
    await record($, 'agent.report', { input: e, result: r })
    return r
  })
  on('skill.prompt', async ($, e, next) => {
    const r = await next(e)
    await record($, 'skill.prompt', {
      skill: e.skill, source: e.source, pluginName: e.pluginName, path: e.path,
      frontmatter: e.frontmatter, textLength: e.text.length, text: e.text,
    })
    return r
  })
  on('turn.start', async ($, e, next) => {
    const r = await next(e)
    await record($, 'turn.start', { agentId: e.agentId, turnId: e.turnId, textHead: e.text.slice(0, 1500), textLength: e.text.length })
    return r
  })
  on('turn.complete', async ($, e, next) => {
    const r = await next(e)
    await record($, 'turn.complete', { input: e, result: r })
    return r
  })
  on('tool.call', async ($, e, next) => {
    await record($, 'tool.call', { tool: e.tool, agentId: (e as any).agentId, skill: (e as any).skill, command: (e as any).command })
    return next(e)
  })
}
