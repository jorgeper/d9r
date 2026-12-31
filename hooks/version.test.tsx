import { expect, test } from 'claude-code/testing'

test('the version comes after what the line says already, and stays what it was', async ($, on) => {
  let installed = '1.2.3'
  let shown: readonly string[] = []
  on('fs.read', () => ({ value: JSON.stringify({ version: installed }) }))
  on('ui.render', { component: 'SessionMode' }, ($, e) => {
    shown = e.props.modes
    const { Text } = $.ui.resolve(e)
    return <Text>{e.props.modes.join(' & ')}</Text>
  })

  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ plugin: 'd9r', surface, component: 'SessionMode', props: { modes: ['focus'] } })
    expect(shown).toEqual(['focus', 'd9r 1.2.3'])
    await ui.unmount()
    installed = '2.0.0'
  }
})
