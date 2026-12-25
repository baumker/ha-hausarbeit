// Karten für Dashboards. Sie laufen direkt in Home Assistant und benutzen dieselben Bausteine wie die App.
import { api, asset, onExpired } from "./api.js";
import { h } from "./dom.js";
import * as format from "./format.js";
import { heatmap, hero, ranking } from "./level.js";
import { placesOf, row } from "./tasks.js";

const UNDO = 8000;
const sources = { state: { cards: new Set() }, stats: { cards: new Set() } };
let styles;
let app;

// Alle Karten teilen sich die Daten. So stimmt nach dem Abhaken auch die Rangliste daneben.
async function load(source) {
  let data = source.data;
  let error;
  try {
    // card=1: Wer nur ein Dashboard ansieht, macht damit noch nicht mit.
    data = await api("GET", `${source === sources.state ? "state" : "stats"}?card=1`);
  } catch (problem) {
    error = problem.message;
  }
  // Ohne Änderung bleibt die Karte stehen, damit Fokus und angetippter Tag erhalten bleiben.
  if (error === source.error && JSON.stringify(data) === JSON.stringify(source.data)) return;
  Object.assign(source, { data, error });
  for (const card of source.cards) card.render();
}

const refresh = () =>
  Promise.all(Object.values(sources).filter((source) => source.cards.size).map((source) => {
    // Karten eines Dashboards starten gleichzeitig und kommen mit einer Anfrage aus.
    source.pending ??= load(source).finally(() => { source.pending = null; });
    return source.pending;
  }));

async function reload() {
  // Eine laufende Anfrage kann noch den alten Stand liefern.
  await Promise.all(Object.values(sources).map((source) => source.pending));
  await refresh();
}

class Card extends HTMLElement {
  static getStubConfig = () => ({});
  static getConfigForm = () => ({ schema: [] });

  constructor() {
    super();
    this.config = {};
    this.view = h("ha-card");
    this.attachShadow({ mode: "open" }).append(this.view);
    this.shadowRoot.adoptedStyleSheets = styles;
  }

  setConfig(config) {
    this.config = config;
    this.render();
  }

  set hass(hass) {
    this.style.colorScheme = hass.themes?.darkMode ? "dark" : "light";
  }

  connectedCallback() {
    this.source.cards.add(this);
    this.render();
    refresh();
  }

  disconnectedCallback() {
    this.source.cards.delete(this);
  }

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  get source() {
    return sources.stats;
  }

  render() {
    const { data, error } = this.source;
    const focused = this.shadowRoot.activeElement?.id;
    this.view.replaceChildren(
      ...(data ? this.content(data) : [!error && h("p", { className: "muted" }, "Lade …")]).flat(Infinity).filter(Boolean),
      error ? h("p", { className: "error", role: "alert" }, error) : "",
    );
    if (focused) this.shadowRoot.getElementById(focused)?.focus({ preventScroll: true });
  }
}

const select = (name, options, more) => ({
  name,
  selector: { select: { mode: "dropdown", options, ...more } },
});

function form(schema, labels, helpers = {}) {
  return { schema, computeLabel: ({ name }) => labels[name], computeHelper: ({ name }) => helpers[name] };
}

class TasksCard extends Card {
  static getConfigForm = () =>
    form(
      [
        select("room", sources.state.data ? placesOf(sources.state.data) : [], { custom_value: true }),
        { name: "days", default: 0, selector: { number: { min: 0, max: 30, mode: "box", unit_of_measurement: "Tage" } } },
        { name: "ask", selector: { boolean: {} } },
      ],
      { room: "Nur dieser Raum oder Bereich", days: "Vorschau", ask: "Beim Abhaken fragen, wer es war" },
      { days: "0 zeigt nur, was jetzt dran ist.", ask: "Praktisch für ein Tablet an der Wand, das alle benutzen." },
    );

  get source() {
    return sources.state;
  }

  content(state) {
    const { room, days = 0 } = this.config;
    const upcoming = state.tasks
      .filter((task) => !task.archived && task.in_season && task.due_in !== null && (!room || task.places.includes(room)))
      .sort((a, b) => a.due_in - b.due_in);
    const shown = upcoming.filter((task) => task.due_in <= days);
    const next = upcoming[shown.length];
    return [
      h(
        "div",
        { className: "head" },
        h("h2", {}, room || "Hausarbeit", " ", h("small", {}, shown.length || "")),
        h("button", { type: "button", id: "app", className: "link", onclick: openApp }, "Öffnen"),
      ),
      shown.length > 0 && h("ul", {}, shown.map((task) => (task.id === this.asking ? this.who(task, state) : this.task(task, state)))),
      !shown.length && h("p", {}, "Gerade ist nichts fällig."),
      !shown.length && next && h("p", { className: "muted" }, `Als Nächstes: ${next.title} · ${format.due(next)}`),
      h("div", { className: "note", role: "status" }, this.note),
    ];
  }

  task(task, state) {
    return row(task, {
      open: openApp,
      complete: (_, button) => {
        // Ein Konto, das die App nie geöffnet hat, gehört niemandem aus der Rangliste, etwa das eines Tablets.
        if (!this.config.ask && state.me) return this.complete(task, button);
        this.asking = task.id;
        this.render();
        this.shadowRoot.querySelector(".who button")?.focus();
      },
    });
  }

  who(task, state) {
    return h(
      "li",
      { className: "task who" },
      h("strong", {}, `${task.title}: Wer war es?`),
      h(
        "div",
        { className: "chips" },
        state.persons.map((person) =>
          h("button", { type: "button", onclick: (event) => this.complete(task, event.currentTarget, [person.id]) },
            h("span", { className: `person c${person.color}` }, person.name))),
        h("button", { type: "button", className: "link", onclick: () => { this.asking = null; this.render(); } }, "Abbrechen"),
      ),
    );
  }

  async complete(task, button, persons) {
    button.disabled = true;
    try {
      const { id } = await api("POST", "entries?card=1", { task: task.id, ...(persons && { persons }) });
      this.asking = null;
      this.say(`${task.title} erledigt`, h("button", { type: "button", className: "link", onclick: () => this.undo(id) }, "Rückgängig"));
      await reload();
    } catch (error) {
      button.disabled = false;
      this.say(error.message);
    }
  }

  async undo(id) {
    try {
      await api("DELETE", `entries/${id}?card=1`);
      this.say();
      await reload();
    } catch (error) {
      this.say(error.message);
    }
  }

  say(...note) {
    clearTimeout(this.timer);
    this.note = note;
    this.render();
    if (note.length) this.timer = setTimeout(() => this.say(), UNDO);
  }
}

const PERIODS = [{ value: "month", label: "Dieser Monat" }, { value: "year", label: "Dieses Jahr" }];
// „total“ steht in Karten von vor 0.12.0 und hieß „Ewig“.
const boardOf = ({ board }) => (["year", "total"].includes(board) ? "year" : "month");

class LevelCard extends Card {
  static getConfigForm = () =>
    form(
      [select("person", (sources.stats.data?.persons ?? []).map(({ id, name }) => ({ value: String(id), label: name }))), select("board", PERIODS)],
      { person: "Person", board: "Zeitraum" },
      { person: "Leer zeigt die Karte allen ihr eigenes Level." },
    );

  content(stats) {
    const { person } = this.config;
    const shown = stats.persons.find(({ id }) => id === (person ? Number(person) : stats.me));
    if (!shown) return [h("p", { className: "muted" }, "Öffne einmal die App Hausarbeit, dann erscheint hier dein Level.")];
    return [person && h("h2", {}, shown.name), hero(stats, shown, boardOf(this.config))];
  }

  getCardSize() {
    return 3;
  }
}

class RankingCard extends Card {
  static getConfigForm = () =>
    form(
      [select("board", PERIODS)],
      { board: "Zuerst anzeigen" },
    );

  setConfig(config) {
    this.choice = { board: boardOf(config), past: false, ownSwitch: true };
    super.setConfig(config);
  }

  content(stats) {
    if (!stats.persons.length) return [h("h2", {}, "Rangliste"), h("p", { className: "muted" }, "Noch macht niemand mit.")];
    return ranking(stats, this.choice, {
      choose: (change) => {
        Object.assign(this.choice, change);
        this.render();
      },
      remember: (change) => Object.assign(this.choice, change),
    });
  }
}

class ActivityCard extends Card {
  who = "all";

  content(stats) {
    return heatmap(stats, this.who, ({ who }) => {
      this.who = who;
      this.render();
    });
  }
}

function openApp() {
  history.pushState(null, "", `/app/${app}`);
  window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
}

async function stylesheet(name) {
  const response = await fetch(asset(name));
  if (!response.ok) throw new Error(`${name}: ${response.status}`);
  return new CSSStyleSheet().replace(await response.text());
}

const CARDS = [
  ["hausarbeit-aufgaben", TasksCard, "Hausarbeit: Aufgaben", "Was dran ist, mit Haken zum Abhaken"],
  ["hausarbeit-level", LevelCard, "Hausarbeit: Level", "Figur, Punkte und Fortschritt"],
  ["hausarbeit-rangliste", RankingCard, "Hausarbeit: Rangliste", "Punkte in diesem Monat und in diesem Jahr"],
  ["hausarbeit-aktivitaet", ActivityCard, "Hausarbeit: Aktivität", "Heatmap der letzten 26 Wochen"],
];

// Aufgerufen von cards-loader.js. login() erneuert die Anmeldung bei der App, wenn sie abgelaufen ist.
export async function define(slug, login) {
  app = slug;
  onExpired(login);
  styles = await Promise.all(["style.css", "cards.css"].map(stylesheet));
  window.customCards ??= [];
  for (const [type, element, name, description] of CARDS) {
    if (customElements.get(type)) continue;
    customElements.define(type, element);
    window.customCards.push({ type, name, description, preview: true });
  }
  document.addEventListener("visibilitychange", () => document.hidden || refresh());
  setInterval(() => document.hidden || refresh(), 60000);
}
