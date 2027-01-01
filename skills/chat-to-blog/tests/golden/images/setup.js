figure('setup', { plays: 'still', size: 'column', height: 200 }, ({ W, wide, pill, wire, title, label }) => {
  const a = wide / 2 + 1, d = W - a, m = W / 2, one = 54, two = 160, line = (from, to, y) => wire(`M${from + wide / 2},${y}H${to - wide / 2}`)
  title(0, 14, 'Each test builds its own'); title(0, 118, 'The tests share one')
  const build = line(a, d, one - 8), drop = line(a, d, one + 8), begin = line(a, m, two), write = line(m, d, two - 8), undo = line(m, d, two + 8)
  pill(a, one, 'Test'); pill(d, one, 'Data'); pill(a, two, 'Test'); pill(m, two, 'Undo', { key: true }); pill(d, two, 'Data')
  label(m, one - 16, 'build it'); label(m, one + 28, 'throw it away'); label((a + m) / 2, two - 12, 'starts'); label((m + d) / 2, two - 16, 'writes'); label((m + d) / 2, two + 36, 'takes it back')
  return async t => { await t.send(build); await t.send(drop, { watch: true }); await t.send(begin); await t.send(write); await t.send(undo) }
})
