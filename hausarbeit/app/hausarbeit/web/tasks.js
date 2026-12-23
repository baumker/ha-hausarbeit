import { h } from "./dom.js";
import * as format from "./format.js";

const BLOCKS = 8;

// Frisch geputzt ist der Balken voll, am Fälligkeitstag leer.
function condition(task) {
  if (task.rhythm === null) return null;
  const share = Math.max(0, Math.min(1, task.due_in / task.rhythm));
  const filled = Math.ceil(share * BLOCKS);
  const level = share > 0.5 ? "good" : share > 0.25 ? "fair" : "low";
  return h(
    "span",
    { className: `condition ${level}`, ariaHidden: "true" },
    Array.from({ length: BLOCKS }, (_, index) => h("i", { className: index < filled ? "on" : "" })),
  );
}

export function placesOf(state) {
  return [...new Set(state.tasks.filter((task) => !task.archived).flatMap((task) => task.places))]
    .sort((a, b) => a.localeCompare(b, "de"));
}

export function row(task, { open, complete }) {
  const late = task.due_in !== null && task.due_in <= 0;
  return h(
    "li",
    { className: late ? "task late" : "task" },
    h(
      "button",
      { type: "button", className: "open", id: `task-${task.id}`, onclick: () => open(task) },
      h("span", { className: "icon", ariaHidden: "true" }, task.symbol || "•"),
      h(
        "span",
        { className: "text" },
        h("strong", {}, task.title),
        h("span", { className: "meta" }, h("span", { className: "due" }, format.due(task)), ` · ${format.minutes(task.effort)}`, task.places.length > 0 && ` · ${format.places(task.places)}`),
        condition(task),
      ),
    ),
    h(
      "button",
      {
        type: "button",
        className: "check",
        ariaLabel: `${task.title} jetzt abhaken`,
        onclick: (event) => complete(task, event.currentTarget),
      },
      "✓",
    ),
  );
}

function placeFilter(places, place, choose) {
  const button = (name, label) =>
    h("button", { type: "button", id: `place-${name}`, ariaPressed: String(name === place), onclick: () => choose(name) }, label);
  return h("div", { className: "places", role: "group", ariaLabel: "Nach Raum filtern" }, button("", "Alle"), places.map((name) => button(name, name)));
}

export function renderTasks(state, place, actions) {
  const places = placesOf(state);
  const here = state.tasks.filter((task) => !task.archived && (!place || task.places.includes(place)));
  const active = here.filter((task) => task.in_season);
  const resting = here.filter((task) => !task.in_season);
  const archived = state.tasks.filter((task) => task.archived);
  if (!state.tasks.length) {
    return [
      h(
        "section",
        { className: "empty" },
        h("h2", {}, "Womit fangt ihr an?"),
        h("p", {}, "Das Startset enthält übliche Aufgaben mit Rhythmus und Aufwand. Ihr wählt aus, was zu euch passt, und könnt später alles ändern."),
        h("button", { type: "button", className: "primary", onclick: actions.starterSet }, "Startset ansehen"),
        h("button", { type: "button", className: "link", onclick: actions.add }, "Eigene Aufgabe anlegen"),
      ),
    ];
  }
  const byDue = (a, b) => a.due_in - b.due_in;
  const groups = [
    ["Jetzt dran", active.filter((task) => task.due_in !== null && task.due_in <= 0).sort(byDue)],
    ["In den nächsten 7 Tagen", active.filter((task) => task.due_in > 0 && task.due_in <= 7).sort(byDue)],
    ["Später", active.filter((task) => task.due_in > 7).sort(byDue)],
    ["Bei Bedarf", active.filter((task) => task.due_in === null)],
  ];
  return [
    places.length > 1 && placeFilter(places, place, actions.choosePlace),
    !groups[0][1].length && h("p", { className: "clear" }, "Gerade ist nichts fällig."),
    groups
      .filter(([, tasks]) => tasks.length)
      .map(([title, tasks]) =>
        h("section", {}, h("h2", {}, title, " ", h("small", {}, tasks.length)), h("ul", {}, tasks.map((task) => row(task, actions))))),
    resting.length > 0 &&
      h(
        "details",
        { open: actions.restingOpen(), ontoggle: (event) => actions.restingOpen(event.target.open) },
        h("summary", {}, `Gerade keine Saison (${resting.length})`),
        h("ul", {}, resting.map((task) => row(task, actions))),
      ),
    archived.length > 0 &&
      h(
        "details",
        {},
        h("summary", {}, `Archiv (${archived.length})`),
        h(
          "ul",
          {},
          archived.map((task) =>
            h(
              "li",
              { className: "plain" },
              h("span", {}, `${task.symbol} ${task.title}`),
              h("button", { type: "button", className: "link", onclick: () => actions.restore(task) }, "Zurückholen"),
            )),
        ),
      ),
  ].flat();
}
