import { expect, mock, test } from 'claude-code/testing'

for (const [name, engine, said] of [
  ['version and commit', { version: '0.1.0', state: 'commit abc1234 on main' }, ['engine 0.1.0 abc1234']],
  ['a record from before the version was in it', { state: 'commit abc1234 on main' }, ['engine abc1234']],
  ['installed from a git address', { version: '0.1.0', state: null }, ['engine 0.1.0']],
  ['no engine', undefined, []],
] as const) {
  test(`the versions come after what the line says already, and stay what they were: ${name}`, async ($, on) => {
    let installed = '1.2.3'
    let shown: readonly string[] = []
    mock.env(on, { USERPROFILE: '/home/ana' })
    on('fs.read', ($, e) => {
      if (!e.path.replaceAll('\\', '/').endsWith('/home/ana/.d9r/engine.json')) return { value: JSON.stringify({ version: installed }) }
      if (!engine) throw new Error('no such file')
      return { value: JSON.stringify(engine) }
    })
    on('ui.render', { component: 'SessionMode' }, ($, e) => {
      shown = e.props.modes
      const { Text } = $.ui.resolve(e)
      return <Text>{e.props.modes.join(' & ')}</Text>
    })

    for (const surface of ['terminal', 'desktop'] as const) {
      const ui = await $.ui.mount({ plugin: 'd9r', surface, component: 'SessionMode', props: { modes: ['focus'] } })
      expect(shown).toEqual(['focus', 'd9r 1.2.3', ...said])
      await ui.unmount()
      installed = '2.0.0'
    }
  })
}
