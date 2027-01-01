/* Replace this with the article's own figures, one file each. engine/kit.js says what a figure can use. */
figure('example', { plays: 'still', size: 'column', height: 70 }, ({ W, wide, pill, wire, label }) => {
  const a = wide / 2 + 1, s = W - a, asks = wire(`M${a + wide / 2},44H${s - wide / 2}`)
  label(W / 2, 28, "what's next?")
  pill(a, 44, 'Agent'); pill(s, 44, 'Script', { key: true })
  return t => t.send(asks)
})
