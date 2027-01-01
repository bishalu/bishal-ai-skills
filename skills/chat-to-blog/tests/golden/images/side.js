side({
  until: 2,
  groups: [[14, 'real work'], [31, 'fixed waits'], [26, 'repeated setup'], [9, 'other servers'], [4, 'the same thing twice']],
  states: { before: { big: 14, words: 'minutes for one run' }, loose: { big: 70, words: 'of 84 blocks of ten seconds tested nothing', watch: [1, 2, 3, 4] }, sorted: { big: 84, words: 'blocks, sorted by where they go', sorted: true } },
  rows: ['are real work, and stay', 'are spent asleep', 'build the same thing again', 'wait for other servers', 'repeat another test'],
  marks: [['h1', 'before'], ['#part-1', 'loose'], ['#part-2', 'sorted'], ['text:look closely at the second row', 'row2']],
})
