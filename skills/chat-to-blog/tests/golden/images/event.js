figure('event', { plays: 'loop', size: 'wide', panel: true, height: 188 }, ({ W, narrow, wide, pill, file, wire, label }) => {
  const a = narrow ? 32 : 70, s = W - a, y = 42, gap = narrow ? 8 : 16, w = Math.min(172, (W - 2 * gap) / 3), x = i => (W - 3 * w - 2 * gap) / 2 + i * (w + gap), mid = W / 2, top = 144
  const across = (from, to, dy) => wire(`M${from},${y + dy}H${to}`), down = (from, side) => wire(`M${from},${y + 20}V92q0,14 ${-14 * side},14H${mid + 26 * side}q${-14 * side},0 ${-14 * side},14V${top}`)
  const ask = across(a + wide / 2, s - wide / 2, -8), tell = across(s - wide / 2, a + wide / 2, 8), save = down(s, 1), check = down(a, -1)
  pill(a, y, 'Test'); pill(s, y, 'App', { key: true })
  label(mid, y - 18, 'place an order'); label(mid, y + 30, "it's saved")
  const [menu, order] = ['menu', 'order', 'receipt'].map((name, i) => file(x(i), top, w, name))
  return async t => {
    menu.done()
    await t.say('The test places an order.'); await t.send(ask)
    await t.say('The app writes the order down.'); await t.send(save); order.done()
    await t.say('It announces that the order is saved.'); await t.send(tell)
    await t.say('The test checks the order at once, and moves on.'); await t.send(check)
  }
})
