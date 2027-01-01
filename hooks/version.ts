import type { EngineInterface, Register } from 'claude-code'

/** The engine as `d9r engine install` recorded it, version and commit, or nothing. `scripts/copilot_status.py` says the same. */
async function engine($: EngineInterface): Promise<string[]> {
  try {
    const home = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME'))
    const was = JSON.parse(await $.fs.read(`${home}/.d9r/engine.json`))
    const known = [was.version, /^commit (\S+)/.exec(was.state ?? '')?.[1]].filter(Boolean)
    return known.length ? [`engine ${known.join(' ')}`] : []
  } catch {
    return []
  }
}

/** Says at the right end of the line under Claude Code's prompt which Deliverator this session runs, and which engine is installed. */
export const register: Register = on => {
  let shown: string[] | undefined // of this session: what is installed later does not change it

  on('ui.render', { component: 'SessionMode' }, async ($, e, next) => {
    shown ??= [`d9r ${JSON.parse(await $.fs.read(`${$.plugin.root}/.claude-plugin/plugin.json`)).version}`, ...(await engine($))]
    return next({ ...e, props: { ...e.props, modes: [...e.props.modes, ...shown] } })
  })
}
