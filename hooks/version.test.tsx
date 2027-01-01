import { expect, mock, test } from 'claude-code/testing'

for (const [name, plugin, engine, said] of [
  ['as their installs recorded them', { now: { version: '1.2.3', shown: 'main' } }, { version: '0.1.0', shown: 'abc1234+' }, ['🍕 d9r main', '🐝 engine abc1234+']],
  ['from before that was recorded', { now: { version: '1.2.3' } }, { version: '0.1.0' }, ['🍕 d9r 1.2.3', '🐝 engine 0.1.0']],
  ['a record of another version', { now: { version: '1.0.0', shown: 'main' } }, undefined, ['🍕 d9r 1.2.3']],
  ['no record', undefined, undefined, ['🍕 d9r 1.2.3']],
] as const) {
  test(`what is installed comes after what the line says already, and stays what it was: ${name}`, async ($, on) => {
    let installed = '1.2.3'
    let shown: readonly string[] = []
    mock.env(on, { USERPROFILE: '/home/ana' })
    on('fs.read', ($, e) => {
      const path = e.path.replaceAll('\\', '/')
      const held = path.endsWith('/home/ana/.d9r/plugin.json') ? plugin : path.endsWith('/home/ana/.d9r/engine.json') ? engine : { version: installed }
      if (!held) throw new Error('no such file')
      return { value: JSON.stringify(held) }
    })
    on('ui.render', { component: 'SessionMode' }, ($, e) => {
      shown = e.props.modes
      const { Text } = $.ui.resolve(e)
      return <Text>{e.props.modes.join(' & ')}</Text>
    })

    for (const surface of ['terminal', 'desktop'] as const) {
      const ui = await $.ui.mount({ plugin: 'd9r', surface, component: 'SessionMode', props: { modes: ['focus'] } })
      expect(shown).toEqual(['focus', ...said])
      await ui.unmount()
      installed = '2.0.0'
    }
  })
}
