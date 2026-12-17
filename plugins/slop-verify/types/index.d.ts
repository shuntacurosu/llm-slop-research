export type VerifyRun = {
  runId: string
  out: string
  agentId: string
  startedAt: number
  count: number
  delivered: boolean
}

declare module 'claude-code' {
  interface PluginState {
    'slop-verify': { runs: VerifyRun[] }
  }
}
