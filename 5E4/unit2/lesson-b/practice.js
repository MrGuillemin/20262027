/* Daily routines practice. Uses the shared answer matcher, shuffle and site styles. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory(require('../../../assets/js/app.js'));
  } else {
    root.RoutinesPractice = factory(root.EnglishPractice);
  }
})(typeof window === 'undefined' ? globalThis : window, function (common) {
  'use strict';

  function translationHint(value, item) {
    const text = common.normalize(value);
    const verb = item.verb.split(' ')[0];
    const baseForms = {
      takes: 'take', goes: 'go', plays: 'play', finishes: 'finish',
      chats: 'chat', talks: 'talk', gets: 'get', does: 'do', has: 'have',
      watches: 'watch', relaxes: 'relax'
    };
    const fixes = [];
    if (item.adverb === 'never' && /\b(?:do|does) not never\b/.test(text)) {
      return 'Never exprime déjà la négation. Enlève don’t ou doesn’t.';
    }
    const base = baseForms[verb];
    if (base) {
      fixes.push([new RegExp('\\b' + base + '\\b', 'g'), verb,
        'Avec ' + item.subject + ', utilise ' + verb + ' au présent simple.']);
    }
    if (base === 'take') {
      fixes.push([/\bgo to school by bus\b/g, 'goes to school by bus',
        'Avec ' + item.subject + ', utilise goes au présent simple.']);
    }
    if (base === 'chat') {
      fixes.push([/\btalk\b/g, 'talks', 'Avec ' + item.subject + ', utilise talks au présent simple.']);
    }
    const first = common.normalize(item.subject);
    if (item.adverb && item.adverb !== 'sometimes') {
      const phrase = first + ' ' + common.normalize(item.verb);
      fixes.push([new RegExp('\\b' + phrase + ' ' + item.adverb + '\\b', 'g'),
        first + ' ' + item.adverb + ' ' + common.normalize(item.verb),
        'Place l’adverbe de fréquence avant le verbe principal.']);
      fixes.push([new RegExp('^' + item.adverb + ' ' + first + '\\b'),
        first + ' ' + item.adverb, 'Place l’adverbe de fréquence avant le verbe principal.']);
      const main = first + ' ' + common.normalize(item.verb) + ' ' + common.normalize(item.time);
      if (item.time) {
        fixes.push([new RegExp('^' + main + ' ' + item.adverb + '$'),
          first + ' ' + item.adverb + ' ' + common.normalize(item.verb) + ' ' + common.normalize(item.time),
          'Place l’adverbe de fréquence avant le verbe principal.']);
      }
    }
    fixes.push(
      [/\b(?:at|on) the (morning|afternoon|evening)\b/g, 'in the $1', 'Utilise IN avec the morning, the afternoon et the evening.'],
      [/\b(?:in|on)(?: the)? (lunchtime|night)\b/g, 'at $1', 'Utilise AT avec lunchtime et night.'],
      [/\b(?:in|at) (saturdays?|sundays?)\b/g, 'on $1', 'Utilise ON devant un jour de la semaine.'],
      [/\b(?:make|makes) (my|your|his|her|our|their) homework\b/g, verb + ' $1 homework', 'Pour « faire ses devoirs », utilise do ou does.'],
      [/\b(?:take|takes) bus\b/g, verb + ' the bus', 'Pour « prendre le bus », utilise take the bus.'],
    );
    if (item.time.startsWith('at ')) {
      const hour = common.normalize(item.time).split(' on ')[0].slice(3);
      if (/^(?:quarter|half|seven|nine|ten)\b/.test(hour)) {
        fixes.push([new RegExp('\\b(?:(?:in|on) )?(?<!at )((?:a )?' + hour + ')\\b', 'g'),
          'at $1', 'Utilise AT devant une heure.']);
        fixes.push([/\bat (?:a )?(?:quarter|half) (?:to|past) [a-z]+\b/g,
          'at ' + hour, 'Dans cette phrase, l’heure attendue est ' + hour + '.']);
      }
    }
    const possessive = common.normalize(item.verb).match(/\b(my|your|his|her|our|their) (homework|friends|lessons)\b/);
    if (possessive) {
      const [, expected, noun] = possessive;
      fixes.push([new RegExp('\\b(?:my|your|his|her|our|their) ' + noun + '\\b', 'g'),
        expected + ' ' + noun, 'Avec ' + item.subject + ', utilise ' + expected + ' ' + noun + '.']);
    }
    for (const [pattern, replacement, hint] of fixes) {
      const revised = text.replace(pattern, replacement);
      if (revised !== text && common.matchAnswer(revised, item.answers)) return hint;
    }
    return '';
  }

  function grade(value, item, type) {
    if (!value.trim()) return { message: 'Donne une réponse avant de vérifier.' };
    if (common.matchAnswer(value, item.answers)) {
      return { correct: true, message: '✓ Correct !' };
    }
    if (type === 'choice') {
      return { message: 'Réponse attendue : ' + item.answers[0] + '. ' + item.explanation };
    }
    if (type === 'ordering') {
      const text = common.normalize(value);
      const subject = common.normalize(item.subject);
      const time = common.normalize(item.time);
      const regularStart = text.startsWith(subject + ' ') || text.startsWith(time + ' ' + subject + ' ');
      if (!regularStart && item.adverb !== 'sometimes') {
        return { message: 'Commence par identifier le sujet de la phrase.' };
      }
      if (!text.includes(item.adverb + ' ' + common.normalize(item.verb))) {
        return { message: 'Place généralement l’adverbe de fréquence avant le verbe principal.' };
      }
      return { message: 'Vérifie la place du complément de temps et l’ordre des mots.' };
    }
    const hint = translationHint(value, item);
    return { message: hint || 'Formulation non reconnue. Compare ta phrase avec cette proposition : ' + item.answers[0] };
  }

  function mount(lesson, options = {}) {
    const document = options.document || window.document;
    const random = options.random || Math.random;
    const host = document.getElementById('exercises');

    function node(tag, text, className) {
      const element = document.createElement(tag);
      if (text !== undefined) element.textContent = text;
      if (className) element.className = className;
      return element;
    }

    function button(text, action, className = 'secondary') {
      const control = node('button', text, className);
      control.type = 'button';
      control.addEventListener('click', action);
      return control;
    }

    function ordering(row, item, feedbackId, changed) {
      const group = node('fieldset');
      group.append(node('legend', item.prompt));
      const bank = node('div', undefined, 'actions');
      const selection = node('div', undefined, 'actions');
      const availableLabel = node('p', 'Groupes disponibles', 'fr');
      const selectionLabel = node('p', 'Ta phrase', 'fr');
      availableLabel.lang = selectionLabel.lang = 'fr';
      group.append(availableLabel, bank, selectionLabel, selection);
      row.append(group);
      const shuffled = common.shuffle(item.groups, random);
      if (shuffled.every((word, i) => word === item.groups[i])) shuffled.push(shuffled.shift());
      const chosen = [];

      function render(focus) {
        const available = [];
        for (const part of shuffled.filter(part => !chosen.includes(part))) {
          const control = button(part, () => {
            chosen.push(part);
            render('remove-' + part);
          });
          available.push({ control, key: 'add-' + part });
        }
        const selected = chosen.map((part, index) => {
          const controls = node('div');
          const remove = button(part, () => {
            chosen.splice(index, 1);
            render('add-' + part);
          });
          remove.setAttribute('aria-label', 'Retirer « ' + part + ' »');
          controls.append(remove);
          const entries = [{ control: remove, key: 'remove-' + part }];
          for (const [offset, symbol, label] of [[-1, '←', 'vers le début'], [1, '→', 'vers la fin']]) {
            const target = index + offset;
            const move = button(symbol, () => {
              [chosen[index], chosen[target]] = [chosen[target], chosen[index]];
              render(symbol + part);
            });
            move.disabled = target < 0 || target >= chosen.length;
            move.setAttribute('aria-label', 'Déplacer « ' + part + ' » ' + label);
            controls.append(move);
            entries.push({ control: move, key: symbol + part });
          }
          return { controls, entries };
        });
        bank.replaceChildren(...available.map(entry => entry.control));
        selection.replaceChildren(...selected.map(entry => entry.controls));
        const entries = [...available, ...selected.flatMap(entry => entry.entries)];
        for (const { control } of entries) control.setAttribute('aria-describedby', feedbackId);
        if (focus) {
          const next = entries.find(entry => entry.key === focus && !entry.control.disabled);
          (next || entries.find(entry => entry.key === 'remove-' + focus.slice(1)))?.control.focus();
          changed(chosen.length === shuffled.length);
        }
      }

      render();
      return () => chosen.join(' ');
    }

    function render(exercise) {
      const section = node('section', undefined, 'exercise');
      section.id = exercise.id;
      const heading = node('h2', exercise.title);
      heading.tabIndex = -1;
      const instruction = node('p', exercise.instructionFr, 'fr');
      instruction.lang = 'fr';
      section.append(heading, node('p', exercise.instruction), instruction, node('p', 'Example: ' + exercise.example, 'notice'));
      const score = node('p', '', 'score');
      score.id = exercise.id + '-score';
      score.lang = 'fr';
      score.setAttribute('role', 'status');
      const correct = new Set();
      const items = common.shuffle(exercise.items, random).slice(0, exercise.count);

      function updateScore() {
        score.textContent = correct.size + ' / ' + items.length + ' réponse(s) correcte(s).';
      }

      for (const [index, item] of items.entries()) {
        const id = exercise.id + '-' + item.id;
        const row = node('div', undefined, 'question');
        const feedback = node('div', '', 'feedback');
        feedback.id = id + '-feedback';
        feedback.lang = 'fr';
        feedback.setAttribute('role', 'status');
        let read;

        function check() {
          const result = grade(read(), item, exercise.type);
          feedback.textContent = result.message;
          feedback.className = 'feedback ' + (result.correct ? 'ok' : 'guidance');
          if (result.correct) correct.add(item.id);
          else correct.delete(item.id);
          updateScore();
        }

        function changed(complete) {
          if (complete) {
            check();
            return;
          }
          feedback.textContent = '';
          feedback.className = 'feedback';
          correct.delete(item.id);
          updateScore();
        }

        if (exercise.type === 'ordering') {
          row.append(node('p', 'Question ' + (index + 1)));
          read = ordering(row, item, feedback.id, changed);
        } else {
          const isChoice = exercise.type === 'choice';
          const label = node('label', (index + 1) + '. ' + item.prompt);
          const field = node(isChoice ? 'select' : 'input');
          field.id = id + '-answer';
          label.htmlFor = field.id;
          field.setAttribute('aria-describedby', feedback.id);
          if (isChoice) {
            const placeholder = node('option', '— choose —');
            placeholder.value = '';
            field.append(placeholder);
            for (const choice of common.shuffle(item.choices, random)) {
              const option = node('option', choice);
              option.value = choice;
              field.append(option);
            }
            field.addEventListener('change', () => changed(Boolean(field.value)));
          } else {
            label.lang = 'fr';
            field.lang = 'en';
            field.type = 'text';
            field.autocomplete = 'off';
            field.addEventListener('input', () => changed(false));
            field.addEventListener('keydown', event => {
              if (event.key === 'Enter' && !event.isComposing) check();
            });
          }
          row.append(label, field);
          read = () => field.value;
          if (!isChoice) {
            const actions = node('div', undefined, 'actions');
            actions.append(button('Check answer', check));
            row.append(actions);
          }
        }
        row.append(feedback);
        section.append(row);
      }

      const actions = node('div', undefined, 'actions');
      actions.append(button('Try again', () => {
        const replacement = render(exercise);
        section.replaceWith(replacement);
        replacement.querySelector('h2').focus();
      }));
      section.append(actions, score);
      updateScore();
      return section;
    }

    host.replaceChildren(...lesson.exercises.map(render));
  }

  return { mount, grade };
});
