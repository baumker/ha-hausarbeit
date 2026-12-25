import { asset } from "./api.js";
import { h } from "./dom.js";

const STEPS = ["Bronze", "Silber", "Gold"];
const NEW_DAYS = 7;
const DAY = 86400000;
const number = new Intl.NumberFormat("de-DE");
const date = new Intl.DateTimeFormat("de-DE", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

const layer = (name) => h("img", { src: asset(`badges/${name}.png`), alt: "" });

// Rahmen und Motiv liegen übereinander. So braucht ein neues Achievement nur ein neues Motiv.
export function badge({ id, step, steps, secret }) {
  const frame = !step ? "offen" : secret ? "geheim" : steps === 1 ? "einmalig" : STEPS[step - 1].toLowerCase();
  return h("span", { className: `badge${step ? "" : " open-badge"}` }, layer(`rahmen-${frame}`), layer(id));
}

const progress = ({ value, goal }) => `${number.format(Math.min(value, goal))} / ${number.format(goal)}`;

function state(item) {
  if (item.step === item.steps) return item.steps > 1 ? "Gold" : "Geschafft";
  return item.steps > 1 ? progress(item) : "Offen";
}

function details(item) {
  const name = item.steps > 1 ? STEPS[item.step - 1] : "Geschafft";
  return [
    h("strong", {}, item.title),
    h("span", {}, item.steps > 1 && item.step < item.steps ? `Für ${STEPS[item.step]}: ${item.text}` : item.text),
    item.step > 0 && h("span", { className: "muted" }, `${name} seit ${date.format(new Date(item.day))}`),
  ].filter(Boolean);
}

export function achievements(stats) {
  const known = stats.achievements.filter((item) => !item.secret);
  const secret = stats.achievements.filter((item) => item.secret);
  const isNew = (item) => item.step > 0 && new Date(stats.today) - new Date(item.day) < NEW_DAYS * DAY;
  const grid = (list) => {
    const info = h("p", { className: "badge-info", ariaLive: "polite", hidden: true });
    const tiles = list.map((item) => {
      const tile = h(
        "button",
        { type: "button", "aria-pressed": "false", onclick: () => {
          for (const other of tiles) other.setAttribute("aria-pressed", String(other === tile));
          info.replaceChildren(...details(item));
          info.hidden = false;
        } },
        badge(item),
        h("strong", {}, item.title),
        h("small", {}, state(item)),
        isNew(item) && h("em", {}, "Neu"),
      );
      return tile;
    });
    return [h("div", { className: "badges" }, tiles), info];
  };
  const done = known.filter((item) => item.step).length;
  return [
    h("h2", { id: "achievements" }, "Achievements ", h("small", {}, `${done} von ${known.length}`)),
    grid(known),
    h("h2", {}, "Geheime Achievements"),
    secret.length > 0 && grid(secret),
    h("p", { className: "note" }, secret.length ? "Vielleicht gibt es noch mehr." : "Hier steht erst etwas, wenn du eins entdeckt hast."),
  ];
}

// Text für die Meldung nach dem Abhaken.
export function announce(title, earned = []) {
  if (!earned.length) return `${title} erledigt`;
  const names = earned.map((item) => (item.steps > 1 ? `${item.title} (${STEPS[item.step - 1]})` : item.title)).join(", ");
  return `${title} erledigt. ${earned.some((item) => item.secret) ? "Geheimes" : "Neues"} Achievement: ${names}`;
}
