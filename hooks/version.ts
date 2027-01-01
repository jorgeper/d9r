import type { EngineInterface, Register } from 'claude-code'

/** What is installed, as its install recorded it, else by its version. `scripts/copilot_status.py` says the same. */
async function installed($: EngineInterface): Promise<string[]> {
  const home = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME'))
  const record = async (name: string) => {
    try {
      return JSON.parse(await $.fs.read(`${home}/.d9r/${name}.json`)) ?? {}
    } catch {
      return {}
    }
  }
  const { version } = JSON.parse(await $.fs.read(`${$.plugin.root}/.claude-plugin/plugin.json`))
  const { now } = await record('plugin') // of another version: this copy was installed in another way
  const mine = now?.version === version ? now.shown : undefined
  const was = await record('engine')
  const engine = was.shown ?? was.version
  return [`🍕 d9r ${mine ?? version}`, ...(engine ? [`🐝 engine ${engine}`] : [])]
}

/** Says at the right end of the line under Claude Code's prompt which Deliverator this session runs, and which engine is installed. */
export const register: Register = on => {
  let shown: string[] | undefined // of this session: what is installed later does not change it

  on('ui.render', { component: 'SessionMode' }, async ($, e, next) => {
    shown ??= await installed($)
    return next({ ...e, props: { ...e.props, modes: [...e.props.modes, ...shown] } })
  })
}
