import type { Register } from 'claude-code'

/** Says at the right end of the line under Claude Code's prompt which Deliverator this session runs. */
export const register: Register = on => {
  let version: string | undefined // of this session: what is installed later does not change it

  on('ui.render', { component: 'SessionMode' }, async ($, e, next) => {
    version ??= JSON.parse(await $.fs.read(`${$.plugin.root}/.claude-plugin/plugin.json`)).version
    return next({ ...e, props: { ...e.props, modes: [...e.props.modes, `d9r ${version}`] } })
  })
}
