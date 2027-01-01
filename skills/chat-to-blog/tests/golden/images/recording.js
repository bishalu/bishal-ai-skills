figure('recording', { plays: 'once', size: 'wide', height: W => W < 700 ? 306 : 142 }, ({ W, wide, pill, gate, wire, title, label }) => {
  const beside = W >= 700, w = beside ? W / 2 - 28 : W
  const half = (x, top, name, from, stop, goal, says) => {
    const a = x + wide / 2 + 1, e = x + w - 38, m = x + w * .6, y = top + 72
    title(x, top + 14, name); const go = wire(`M${a + wide / 2},${y}H${m - 7}`); wire(`M${m + 7},${y}H${e - wide / 2}`, { off: true })
    pill(a, y, from); pill(e, y, goal); label((a + m) / 2, y + 58, says)
    return { go, at: gate(m, y, stop), back: wire(`M${m - 1},${y + 20}q0,16 -16,16H${a + 16}q-16,0 -16,-16`) }
  }
  const down = half(0, 0, 'Their server is down', 'Test', 'recording', 'Server', 'answered from the file')
  const changed = beside ? half(W / 2 + 28, 0, 'Their replies change', 'Nightly', 'compare', 'Release', 'stopped') : half(0, 164, 'Their replies change', 'Nightly', 'compare', 'Release', 'stopped')
  return async t => { await t.send(down.go, { stops: 'caught' }); await t.send(down.back); await t.wait(500); await t.send(changed.go, { stops: 'refused' }); await t.send(changed.back, { watch: true }) }
})
