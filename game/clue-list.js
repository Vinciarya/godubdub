import { makeElement } from "./board.js";

const buttons = document.getElementById("clue-list").getElementsByTagName("button");

export function buildClueList(puzzle) {
  for (const direction of ["across", "down"]) {
    const words = puzzle.words.filter((word) => word.direction === direction);
    document.getElementById(direction).replaceChildren(...words.map(makeRow));
  }
}

export function drawClueList(puzzle) {
  for (const button of buttons) {
    const word = puzzle.words.find(({ id }) => id === button.dataset.word);
    const state = puzzle.wordState(word);
    button.dataset.state = state;
    button.ariaCurrent = word === puzzle.word;
    button.lastElementChild.textContent = ["solved", "wrong"].includes(state)
      ? state
      : `${word.answer.length} letters`;
  }
}

function makeRow(word) {
  const button = makeElement("button", "row");
  button.dataset.word = word.id;
  button.append(makeElement("b", "", word.id), makeElement("span", "", word.clue), makeElement("small", ""));
  const item = document.createElement("li");
  item.append(button);
  return item;
}
