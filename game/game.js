import { buildBoard, drawBoard, focusCell } from "./board.js";
import { buildClueList, drawClueList } from "./clue-list.js";
import { chosenTopic, openNews } from "./news.js";
import { loadPuzzle } from "./puzzle.js";
import { playSound, toggleSound } from "./sound.js";

const PUZZLE_NAMES = ["final-3", "final-1", "final-2"];
const KNOB_DEGREES = 50;
const ARROWS = {
  ArrowUp: [-1, 0],
  ArrowDown: [1, 0],
  ArrowLeft: [0, -1],
  ArrowRight: [0, 1],
};
const KEY_ACTIONS = { Backspace: eraseLetter, Enter: checkLetters, " ": turn };

const find = (id) => document.getElementById(id);

const loads = await Promise.allSettled(PUZZLE_NAMES.map(loadPuzzle));
const puzzles = loads.filter(({ status }) => status === "fulfilled").map(({ value }) => value);
const unreadPuzzles = new Set(puzzles);
let puzzle = puzzles[0];

function draw() {
  drawBoard(puzzle, chosenTopic());
  drawClueList(puzzle);
}

function refresh() {
  draw();
  focusCell(puzzle);
}

function changeLetter(change, sound) {
  const solvedBefore = puzzle.solvedWords.length;
  change();
  playSound(puzzle.solvedWords.length > solvedBefore ? "solved" : sound);
}

function typeLetter(event) {
  const letter = (event.data ?? event.target.value).slice(-1).toUpperCase();
  if (/^[A-Z]$/.test(letter)) {
    if (!puzzle.canWrite) puzzle.stepInWord(1);
    if (puzzle.canWrite) {
      changeLetter(() => puzzle.write(letter), "type");
      puzzle.stepInWord(1);
    }
  } else if (event.target.value === "" && puzzle.canWrite) {
    changeLetter(() => puzzle.erase(), "erase");
  }
  refresh();
}

function eraseLetter() {
  if (!puzzle.letters.has(puzzle.cell) || !puzzle.canWrite) puzzle.stepInWord(-1);
  if (puzzle.canWrite) changeLetter(() => puzzle.erase(), "erase");
  refresh();
}

function showLetter() {
  if (!puzzle.isRight(puzzle.cell)) changeLetter(() => puzzle.showLetter(), "type");
  puzzle.stepInWord(1);
  refresh();
}

function checkLetters() {
  puzzle.checkLetters();
  playSound(puzzle.wrongCells.size > 0 ? "wrong" : "right");
  refresh();
}

function clearWord() {
  puzzle.clearWord();
  playSound("erase");
  refresh();
}

function turn() {
  puzzle.turn();
  refresh();
}

function goToNextClue() {
  puzzle.selectNextWord();
  playSound("nextClue");
  refresh();
}

function openNextPuzzle() {
  const next = (puzzles.indexOf(puzzle) + 1) % puzzles.length;
  puzzle = puzzles[next];
  puzzle.selectWord(puzzle.words[0]);
  find("knob").style.setProperty("--turn", `${next * KNOB_DEGREES}deg`);
  playSound("nextPuzzle");
  startPuzzle();
}

function startPuzzle() {
  buildBoard(puzzle);
  buildClueList(puzzle);
  refresh();
  if (unreadPuzzles.delete(puzzle)) openNews(puzzle);
}

function readNews() {
  playSound("nextClue");
  openNews(puzzle);
}

function showHint() {
  if (puzzle.isFinished) return;
  changeLetter(() => puzzle.showHint(), "nextClue");
  refresh();
}

function goToClickedClue(event) {
  const row = event.target.closest("button");
  if (!row) return;
  puzzle.selectWord(puzzle.words.find((word) => word.id === row.dataset.word));
  playSound("nextClue");
  refresh();
}

function pressKey(event) {
  if (event.isComposing) return;
  if (event.key in ARROWS) {
    puzzle.moveInGrid(ARROWS[event.key]);
    refresh();
  } else if (event.key in KEY_ACTIONS) {
    KEY_ACTIONS[event.key]();
  } else {
    return;
  }
  event.preventDefault();
}

function turnOnSecondClick(event) {
  if (event.target === document.activeElement) turn();
}

function openClickedCell(event) {
  if (event.target.dataset.cell === puzzle.cell) puzzle.isOpen = true;
}

function selectFocusedCell(event) {
  const { cell } = event.target.dataset;
  if (cell !== puzzle.cell) {
    puzzle.selectCell(cell);
    draw();
  }
  event.target.select();
}

function pushJoystick(event) {
  const box = event.currentTarget.getBoundingClientRect();
  const right = event.clientX - box.left - box.width / 2;
  const down = event.clientY - box.top - box.height / 2;
  const isSideways = Math.abs(right) > Math.abs(down);
  puzzle.moveInGrid(isSideways ? [0, Math.sign(right)] : [Math.sign(down) || -1, 0]);
  playSound("move");
  refresh();
}

function leanJoystick([down, right]) {
  find("joystick").style.setProperty("--down", down);
  find("joystick").style.setProperty("--right", right);
}

function switchSound(event) {
  event.currentTarget.ariaPressed = toggleSound();
}

const letters = find("letters");
letters.addEventListener("pointerdown", turnOnSecondClick);
letters.addEventListener("focusin", selectFocusedCell);
letters.addEventListener("click", openClickedCell);
letters.addEventListener("input", typeLetter);
letters.addEventListener("keydown", pressKey);

find("knob").addEventListener("click", openNextPuzzle);
find("joystick").addEventListener("click", pushJoystick);
find("show").addEventListener("click", showLetter);
find("check").addEventListener("click", checkLetters);
find("clear").addEventListener("click", clearWord);
find("turn").addEventListener("click", turn);
find("read").addEventListener("click", readNews);
find("hint").addEventListener("click", showHint);
find("clue-list").addEventListener("click", goToClickedClue);
find("next-clue").addEventListener("click", goToNextClue);
find("news").addEventListener("close", refresh);
find("sound").addEventListener("click", switchSound);

document.addEventListener("keydown", (event) => leanJoystick(ARROWS[event.key] ?? [0, 0]));
document.addEventListener("keyup", () => leanJoystick([0, 0]));

startPuzzle();
