const BLOCK = "#";
export const HINT = { none: 0, meaning: 1, firstLetter: 2, story: 3 };
const STEPS = { across: [0, 1], down: [1, 0] };

const nameCell = (row, column) => `${row},${column}`;

function moveCell(cell, [rowStep, columnStep]) {
  const [row, column] = cell.split(",").map(Number);
  return nameCell(row + rowStep, column + columnStep);
}

function findCells({ row, col, direction, answer }) {
  const [rowStep, columnStep] = STEPS[direction];
  return [...answer].map((_, index) => nameCell(row + index * rowStep, col + index * columnStep));
}

export async function loadPuzzle(name) {
  const response = await fetch(`../results/${name}.json`);
  if (!response.ok) throw new Error(`Could not load ${name}: status ${response.status}`);
  return new Puzzle(await response.json());
}

export class Puzzle {
  #cell;
  isOpen = false;
  answers = new Map();
  letters = new Map();
  wrongCells = new Set();
  hints = new Map();
  helpedWords = new Set();

  constructor({ news_date, grid, words, plays }) {
    this.newsDate = news_date;
    this.plays = plays;
    this.words = words.map((word) => ({ ...word, cells: findCells(word) }));
    this.squares = grid.flatMap((line, row) => [...line].map((_, column) => nameCell(row + 1, column + 1)));
    [...grid.join("")].forEach((letter, index) => {
      if (letter !== BLOCK) this.answers.set(this.squares[index], letter);
    });
    this.selectWord(this.words[0]);
  }

  get cell() {
    return this.#cell;
  }

  set cell(cell) {
    if (cell !== this.#cell) this.isOpen = false;
    this.#cell = cell;
  }

  get canWrite() {
    return this.isOpen || !this.isLocked(this.cell);
  }

  get solvedWords() {
    return this.words.filter((word) => word.cells.every((cell) => this.isRight(cell)));
  }

  get stories() {
    return [...new Map(this.words.map(({ topic, source }) => [source.url, { ...source, topic }])).values()];
  }

  get isFinished() {
    return this.solvedWords.length === this.words.length;
  }

  isRight(cell) {
    return this.letters.get(cell) === this.answers.get(cell);
  }

  isFilled(word) {
    return word.cells.every((cell) => this.letters.has(cell));
  }

  isLocked(cell) {
    return !this.wrongCells.has(cell) && this.wordsAt(cell).some((word) => this.isFilled(word));
  }

  wordsAt(cell) {
    return this.words.filter((word) => word.cells.includes(cell));
  }

  wordState(word) {
    if (this.solvedWords.includes(word)) return "solved";
    if (word.cells.some((cell) => this.wrongCells.has(cell))) return "wrong";
    if (word === this.word) return "selected";
    if (word.cells.some((cell) => this.letters.has(cell))) return "started";
    return "empty";
  }

  cellState(cell) {
    if (this.wrongCells.has(cell)) return "wrong";
    if (this.word.cells.includes(cell) && !this.solvedWords.includes(this.word)) return "selected";
    if (this.wordsAt(cell).some((word) => this.solvedWords.includes(word))) return "solved";
    if (this.letters.has(cell)) return "started";
    return "empty";
  }

  selectCell(cell) {
    this.cell = cell;
    if (!this.word.cells.includes(cell)) this.word = this.wordsAt(cell)[0];
  }

  selectWord(word) {
    this.word = word;
    this.cell = word.cells.find((cell) => !this.letters.has(cell)) ?? word.cells[0];
  }

  selectNextWord() {
    this.selectWord(this.words[(this.words.indexOf(this.word) + 1) % this.words.length]);
  }

  turn() {
    this.word = this.wordsAt(this.cell).find((word) => word !== this.word) ?? this.word;
  }

  stepInWord(distance) {
    const { cells } = this.word;
    let next = cells.indexOf(this.cell) + distance;
    while (next in cells && this.isLocked(cells[next])) next += distance;
    this.cell = cells[next] ?? this.cell;
  }

  moveInGrid(step) {
    let next = moveCell(this.cell, step);
    while (this.squares.includes(next) && !this.answers.has(next)) next = moveCell(next, step);
    if (!this.answers.has(next)) return;
    const direction = step[0] === 0 ? "across" : "down";
    this.cell = next;
    this.word = this.wordsAt(next).find((word) => word.direction === direction) ?? this.wordsAt(next)[0];
  }

  write(letter) {
    this.letters.set(this.cell, letter);
    this.wrongCells.delete(this.cell);
  }

  erase(cell = this.cell) {
    this.letters.delete(cell);
    this.wrongCells.delete(cell);
  }

  showLetter() {
    if (this.isRight(this.cell)) return;
    this.write(this.answers.get(this.cell));
    this.markHelped(this.cell);
  }

  hintFor(word) {
    return this.hints.get(word) ?? HINT.none;
  }

  showHint() {
    const hint = Math.min(this.hintFor(this.word) + 1, HINT.story);
    this.hints.set(this.word, hint);
    this.helpedWords.add(this.word);
    if (hint === HINT.firstLetter) {
      this.cell = this.word.cells[0];
      this.showLetter();
      this.selectWord(this.word);
    }
  }

  checkLetters() {
    this.wrongCells = new Set([...this.letters.keys()].filter((cell) => !this.isRight(cell)));
    this.wrongCells.forEach((cell) => this.markHelped(cell));
  }

  markHelped(cell) {
    this.wordsAt(cell).forEach((word) => this.helpedWords.add(word));
  }

  clearWord() {
    const keptWords = this.words.filter((word) => word !== this.word && this.isFilled(word));
    const keptCells = [...keptWords, ...this.solvedWords].flatMap((word) => word.cells);
    this.word.cells.filter((cell) => !keptCells.includes(cell)).forEach((cell) => this.erase(cell));
    this.selectWord(this.word);
  }
}
