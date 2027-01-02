import { HINT } from "./puzzle.js";

const find = (id) => document.getElementById(id);

export function makeElement(tag, className, text = "") {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

function buildKey(puzzle, cell) {
  const key = makeElement("label", "key cell");
  const input = makeElement("input", "cap");
  Object.assign(input, { autocomplete: "off", autocapitalize: "characters", spellcheck: false });
  input.dataset.cell = cell;
  const firstWord = puzzle.words.find((word) => word.cells[0] === cell);
  key.append(input, makeElement("span", "number", firstWord ? parseInt(firstWord.id) : ""));
  return key;
}

export function buildBoard(puzzle) {
  const squares = puzzle.squares.map((cell) =>
    puzzle.answers.has(cell) ? buildKey(puzzle, cell) : makeElement("span", "socket"),
  );
  find("letters").replaceChildren(...squares);
  const date = new Date(puzzle.newsDate);
  find("news-date").dateTime = puzzle.newsDate;
  find("news-date").textContent = date.toLocaleDateString("en-GB", { dateStyle: "long", timeZone: "UTC" });
}

export function drawBoard(puzzle, topic) {
  find("letters").querySelectorAll("input").forEach((input) => drawKey(puzzle, input));
  drawPills(puzzle);
  drawClue(puzzle, topic);
  find("device").dataset.state = boardState(puzzle);
}

export function focusCell(puzzle) {
  find("letters").querySelector(`[data-cell="${puzzle.cell}"]`).focus();
}

function drawKey(puzzle, input) {
  const { cell } = input.dataset;
  const isCurrent = cell === puzzle.cell;
  const word = puzzle.word.cells.includes(cell) ? puzzle.word : puzzle.wordsAt(cell)[0];
  input.value = puzzle.letters.get(cell) ?? "";
  input.tabIndex = isCurrent ? 0 : -1;
  input.ariaLabel = `${word.id}, ${word.clue}, letter ${word.cells.indexOf(cell) + 1} of ${word.cells.length}`;
  input.parentElement.dataset.state = puzzle.cellState(cell);
  input.parentElement.classList.toggle("current", isCurrent);
}

function drawPills(puzzle) {
  const states = puzzle.words.map((word) => puzzle.wordState(word));
  for (const pill of find("pills").children) {
    const count = states.filter((state) => state === pill.dataset.state).length;
    pill.lastElementChild.textContent = count;
    pill.classList.toggle("none", count === 0);
  }
}

function drawClue(puzzle, topic) {
  const { word } = puzzle;
  const hint = puzzle.isFinished ? HINT.none : puzzle.hintFor(word);
  find("clue-title").textContent = puzzle.isFinished ? "All solved" : `${word.id} · ${word.answer.length} letters`;
  find("clue-text").textContent = puzzle.isFinished ? describeScores(puzzle, topic) : word.clue;
  find("clue-hint").textContent = hint >= HINT.meaning ? `Hint: ${word.hint}` : "";
  find("story-link").hidden = hint < HINT.story;
  find("story-link").href = word.source.url;
  find("hint-count").textContent = `${hint}/${HINT.story}`;
}

function describeScores({ words, helpedWords, plays }, topic) {
  const fan = plays.filter(({ persona }) => persona === `${topic}_fan`);
  const scores = (fan.length > 0 ? fan : plays).map(
    ({ persona, words_solved }) => `${persona.replaceAll("_", " ")} ${words_solved}`,
  );
  return (
    `You solved ${words.length - helpedWords.size} of ${words.length} without help. ` +
    `AI scores: ${scores.join(", ")}.`
  );
}

function boardState(puzzle) {
  if (puzzle.isFinished) return "solved";
  return puzzle.wrongCells.size > 0 ? "wrong" : "empty";
}
