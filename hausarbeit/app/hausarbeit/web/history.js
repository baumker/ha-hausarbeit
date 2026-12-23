import { h } from "./dom.js";
import * as format from "./format.js";

function entryRow(entry, persons, deleted, actions) {
  const people = entry.persons.map((id) => persons.get(id));
  const text = [
    h("span", { className: "icon", ariaHidden: "true" }, entry.symbol || "•"),
    h(
      "span",
      { className: "text" },
      h("strong", {}, entry.title),
      h(
        "span",
        { className: "meta" },
        people.map((person) => h("span", { className: `person c${person.color}` }, person.name)),
        ` ${format.time(entry.finished_at)} · ${format.minutes(entry.duration)}`,
      ),
      entry.comment && h("span", { className: "note" }, entry.comment),
    ),
  ];
  return h(
    "li",
    { className: "task" },
    deleted
      ? [
          h("div", { className: "open" }, text),
          h("button", { type: "button", className: "link", onclick: () => actions.restore(entry) }, "Zurückholen"),
        ]
      : h("button", { type: "button", className: "open", id: `entry-${entry.id}`, onclick: () => actions.edit(entry) }, text),
  );
}

export function renderHistory(history, state, actions) {
  const persons = new Map(state.persons.map((person) => [person.id, person]));
  const days = new Map();
  for (const entry of history.entries) {
    const day = format.day(entry.finished_at);
    days.set(day, [...(days.get(day) ?? []), entry]);
  }
  return [
    h(
      "label",
      { className: "switch" },
      h("input", { type: "checkbox", id: "removed", checked: history.removed, onchange: (event) => actions.showRemoved(event.target.checked) }),
      "Gelöschte Einträge zeigen",
    ),
    !history.entries.length &&
      h("p", { className: "clear" }, history.removed ? "Es gibt keine gelöschten Einträge." : "Hier steht, was ihr abgehakt habt."),
    [...days].map(([day, entries]) =>
      h("section", {}, h("h2", {}, day), h("ul", {}, entries.map((entry) => entryRow(entry, persons, history.removed, actions))))),
    history.more && h("button", { type: "button", className: "more", onclick: actions.more }, "Ältere laden"),
  ].flat();
}
