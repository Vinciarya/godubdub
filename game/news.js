import { makeElement } from "./board.js";

const EVERYTHING = "everything";

const dialog = document.getElementById("news");
const form = document.getElementById("news-form");

export const chosenTopic = () => new FormData(form).get("topic");

export function openNews(puzzle) {
  drawStories(puzzle);
  form.onchange = () => drawStories(puzzle);
  dialog.showModal();
}

function drawStories({ stories }) {
  const topic = chosenTopic();
  const isFull = (story) => topic === EVERYTHING || story.topic === topic;
  drawGroup("full-stories", stories.filter(isFull).map(makeLink));
  drawGroup("headlines", stories.filter((story) => !isFull(story)).map((story) => story.title));
}

function drawGroup(id, contents) {
  const group = document.getElementById(id);
  group.hidden = contents.length === 0;
  group.querySelector("ul").replaceChildren(...contents.map(makeItem));
}

function makeItem(content) {
  const item = document.createElement("li");
  item.append(content);
  return item;
}

function makeLink({ title, url }) {
  const link = makeElement("a", "full-story", title);
  return Object.assign(link, { href: url, target: "_blank", rel: "noopener noreferrer" });
}
