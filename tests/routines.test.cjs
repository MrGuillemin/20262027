const test = require('node:test');
const assert = require('node:assert/strict');
const { grade } = require('../5E4/unit2/lesson-b/practice.js');
const bank = require('../5E4/unit2/lesson-b/questions.json');

test('each routines bank supplies 30 distinct prompts and draws ten questions', () => {
  for (const exercise of bank) {
    assert.equal(exercise.count, 10);
    assert.equal(exercise.items.length, 30);
    assert.equal(new Set(exercise.items.map(item => item.prompt)).size, 30);
    for (const item of exercise.items) {
      for (const answer of item.answers) assert.equal(grade(answer, item, exercise.type).correct, true);
    }
  }
  for (const adverb of ['always', 'often', 'sometimes', 'rarely', 'never']) {
    assert.equal(bank[1].items.filter(item => item.answers[0] === adverb).length, 6);
  }
});

test('the corrector accepts word order and translation variants and gives grounded French feedback', () => {
  const ordered = bank[0].items;
  const translated = bank[3].items;
  assert.equal(grade('At lunchtime, Harry often chats with his friends.', ordered[2], 'ordering').correct, true);
  assert.equal(grade('MY SISTER HAS SCIENCE IN THE MORNING SOMETIMES!', ordered[0], 'ordering').correct, true);
  assert.equal(grade('Oliver always goes to school by bus!', translated[0], 'text').correct, true);
  assert.equal(grade('At a quarter past three, Harry finishes his classes.', translated[4], 'text').correct, true);
  assert.equal(grade('Emily talks to her friends at lunchtime.', translated[6], 'text').correct, true);
  assert.equal(grade('Before lunchtime Sophie never plays football.', translated[2], 'text').correct, true);
  assert.match(grade('Oliver always take the bus to school.', translated[0], 'text').message, /utilise takes/);
  assert.match(grade('Oliver takes the bus to school always.', translated[0], 'text').message, /avant le verbe principal/);
  assert.match(grade("Sophie doesn't never play football before lunch.", translated[2], 'text').message, /Never exprime déjà/);
  assert.match(grade('Harry finishes his lessons quarter past three.', translated[4], 'text').message, /Utilise AT/);
  assert.match(grade('At lunchtime Emily chats with their friends.', translated[6], 'text').message, /her friends/);
  assert.match(grade('Oliver bus school always takes the.', translated[0], 'text').message, /Formulation non reconnue/);
});
