import { api } from "./api.js";
import { h, showToast } from "./dom.js";
import * as format from "./format.js";

const dialog = document.querySelector("#dialog");
let trigger;

// Ein Formular im Dialog. submit() liefert erst true, wenn gespeichert wurde.
export function openForm(title, fields, submitLabel, submit, extra) {
  const error = h("p", { className: "error", role: "alert" });
  const save = h("button", { type: "submit", className: "primary" }, submitLabel);
  const form = h(
    "form",
    {
      onsubmit: async (event) => {
        event.preventDefault();
        save.disabled = true;
        error.textContent = "";
        try {
          await submit();
          dialog.close();
        } catch (problem) {
          error.textContent = problem.message;
        } finally {
          save.disabled = false;
        }
      },
    },
    h("h2", { id: "dialog-title" }, title),
    fields,
    error,
    h("div", { className: "actions" }, h("button", { type: "button", onclick: () => dialog.close() }, "Abbrechen"), save),
    extra,
  );
  trigger = document.activeElement?.id;
  dialog.replaceChildren(form);
  if (!dialog.open) dialog.showModal();
}

// Die Liste wird nach dem Speichern neu aufgebaut, darum wird das Element über seine id wiedergefunden.
export const restoreFocus = () => trigger && document.getElementById(trigger)?.focus();

export const field = (label, input, hint) =>
  h("label", { className: "field" }, h("span", {}, label), input, hint && h("small", {}, hint));

const minutesInput = (value) =>
  h("input", { type: "number", inputMode: "numeric", min: 1, max: 1440, required: true, value });

function entryFields(entry, persons) {
  const start = format.inputTime(new Date(entry.finished_at ?? Date.now()));
  const when = h("input", { type: "datetime-local", required: true, value: start, max: format.inputTime(new Date()) });
  const minutes = minutesInput(entry.duration);
  const note = h("input", { type: "text", maxLength: 500, value: entry.comment ?? "" });
  const boxes = persons
    .map((person) =>
      h("input", { type: "checkbox", value: person.id, checked: entry.persons.includes(person.id) }));
  const names = new Map(persons.map((person) => [person.id, person.name]));
  return {
    elements: [
      h(
        "fieldset",
        {},
        h("legend", {}, "Wer?"),
        h("div", { className: "chips" }, boxes.map((box) => h("label", {}, box, h("span", {}, names.get(Number(box.value)))))),
      ),
      field("Wann?", when),
      field("Dauer in Minuten", minutes, entry.id ? null : "Ändert nichts an den Punkten."),
      field("Notiz", note),
    ],
    read: () => ({
      persons: boxes.filter((box) => box.checked).map((box) => Number(box.value)),
      duration: Number(minutes.value),
      comment: note.value,
      // Unverändert heißt: Zeitpunkt samt Sekunden behalten, bei neuen Einträgen jetzt.
      ...(when.value === start ? {} : { finished_at: new Date(when.value).toISOString() }),
    }),
  };
}

export function openTask(task, state, { reload, onDone }) {
  const form = entryFields({ duration: task.effort, persons: [state.me.id] }, state.persons);
  openForm(
    `${task.symbol} ${task.title}`.trim(),
    [h("p", { className: "muted" }, `${format.rhythm(task)} · ${format.due(task)}${task.season ? ` · ${format.season(task.season)}` : ""}`), form.elements],
    "Erledigt",
    async () => onDone(task, await api("POST", "entries", { task: task.id, ...form.read() })),
    h("button", { type: "button", className: "link", onclick: () => editTask(task, state, reload) }, "Aufgabe bearbeiten"),
  );
}

export function editEntry(entry, state, reload) {
  const form = entryFields(entry, state.persons);
  const remove = async () => {
    try {
      await api("DELETE", `entries/${entry.id}`);
    } catch (problem) {
      return showToast(problem.message);
    }
    dialog.close();
    await reload();
    showToast("Eintrag gelöscht", {
      label: "Rückgängig",
      run: async () => {
        await api("POST", `entries/${entry.id}/restore`).catch((problem) => showToast(problem.message));
        await reload();
      },
    });
  };
  openForm(
    `${entry.symbol} ${entry.title}`.trim(),
    form.elements,
    "Speichern",
    async () => {
      await api("PUT", `entries/${entry.id}`, form.read());
      await reload();
    },
    h("button", { type: "button", className: "link danger", onclick: remove }, "Eintrag löschen"),
  );
}

const SYMBOLS = [
  "🧹", "🧽", "🧼", "🪣", "🫧", "🧴", "🪶", "🧻",
  "🛁", "🚿", "🚽", "🪥", "🪞", "🧖", "🛏️", "🛋️",
  "🍽️", "🍳", "🥘", "🧊", "☕", "🔥", "🚰", "🥫",
  "🧺", "👕", "🧦", "👟", "🪡", "🪟", "🚪", "🪜",
  "🗑️", "♻️", "📦", "🍾", "🛒", "📬", "🧾", "🔑",
  "🪴", "🌱", "🍂", "❄️", "🐈", "🐕", "🐟", "🧸",
  "🚗", "🚲", "🔧", "💡", "🔋", "🤖", "🖥️", "📚",
];

// Zugeklappt steht nur das aktuelle Symbol da. Eigene Emojis gehen weiter über die Tastatur.
function symbolPicker(value) {
  const input = h("input", { type: "text", maxLength: 16, value, placeholder: "Emoji", ariaLabel: "Eigenes Emoji" });
  const current = h("span", { className: "icon" });
  const buttons = SYMBOLS.map((symbol) =>
    h("button", { type: "button", onclick: () => { input.value = symbol; update(); picker.open = false; picker.firstChild.focus(); } }, symbol));
  const picker = h(
    "details",
    { className: "symbols" },
    h("summary", {}, "Symbol ", current),
    h("div", { className: "grid" }, buttons),
    h("label", { className: "field" }, h("span", {}, "Oder ein eigenes Emoji"), input),
  );
  const update = () => {
    current.textContent = input.value.trim() || "auswählen";
    for (const button of buttons) button.setAttribute("aria-pressed", button.textContent === input.value.trim());
  };
  input.addEventListener("input", update);
  update();
  return { element: picker, read: () => input.value };
}

const RHYTHMS = [1, 2, 3, 4, 7, 14, 30, 90, 180, 365];
const MAX_EVERY = 12;
const DAY = 86400000;

const option = (value, label, chosen) => h("option", { value, selected: value === chosen }, label);
const numbers = (count) => Array.from({ length: count }, (_, index) => index + 1);
const isoDay = (date) => format.inputTime(date).slice(0, 10);

// Zählt Wochen oder Monate, damit sich zwei Termine vergleichen lassen.
function turn(day, weekly) {
  const [year, month, date] = day.split("-").map(Number);
  return weekly ? Math.floor((Date.UTC(year, month - 1, date) / DAY + 3) / 7) : year * 12 + month;
}

// Für jede Woche oder jeden Monat, der als Nächstes an der Reihe sein kann, der erste Termin ab heute.
function nextDates(every, weekdays, monthDay) {
  const now = new Date();
  const [year, month, today] = [now.getFullYear(), now.getMonth(), now.getDate()];
  const monday = today - ((now.getDay() + 6) % 7);
  const dates = [];
  for (let step = 0; dates.length < every; step++) {
    const days = monthDay
      ? [new Date(year, month + step, Math.min(monthDay, new Date(year, month + step + 1, 0).getDate()))]
      : weekdays.map((weekday) => new Date(year, month, monday + step * 7 + weekday));
    const first = days.find((day) => day >= new Date(year, month, today));
    if (first) dates.push(first);
  }
  return dates;
}

function rhythmFields(task) {
  const fixed = task?.weekdays.length ? "weeks" : task?.month_day ? "months" : null;
  const chosen = task ? fixed ?? (task.rhythm === null ? "" : "days") : "weeks";
  const mode = h(
    "select",
    { onchange: () => update() },
    option("weeks", "An festen Wochentagen", chosen),
    option("months", "An einem festen Tag im Monat", chosen),
    option("days", "Einige Tage nach dem letzten Mal", chosen),
    option("", "Bei Bedarf", chosen),
  );

  const today = new Date();
  const picked = fixed === "weeks" ? task.weekdays : [(today.getDay() + 6) % 7];
  const boxes = format.WEEKDAYS.map((name, index) =>
    h("input", { type: "checkbox", value: index, checked: picked.includes(index), ariaLabel: name, onchange: () => update() }));
  const weekdays = h(
    "fieldset",
    {},
    h("legend", {}, "An welchen Tagen?"),
    h("div", { className: "days" }, boxes.map((box, index) => h("label", {}, box, h("span", {}, format.WEEKDAYS[index].slice(0, 2))))),
  );
  const monthDay = h(
    "select",
    { onchange: () => update() },
    numbers(31).map((day) => option(day, day === 31 ? "Am letzten Tag" : `Am ${day}.`, task?.month_day ?? today.getDate())),
  );
  const monthDayField = field("An welchem Tag?", monthDay);
  const shortMonths = h("small", { className: "muted" }, "In kürzeren Monaten gilt der letzte Tag.");
  monthDayField.append(shortMonths);

  const everySelect = (own, one, many) =>
    h("select", { onchange: () => update() }, numbers(MAX_EVERY).map((count) => option(count, format.every(count, one, many), fixed === own ? task.rhythm : 1)));
  const weeks = everySelect("weeks", "Jede Woche", "Wochen");
  const months = everySelect("months", "Jeden Monat", "Monate");
  const weeksField = field("In welchem Abstand?", weeks);
  const monthsField = field("In welchem Abstand?", months);

  // Bei „alle 2 Wochen“ muss klar sein, welche Woche gemeint ist.
  let wanted = task?.starts;
  const starts = h("select", { onchange: () => { wanted = starts.value; } });
  const startsField = field("Nächstes Mal", starts);

  const days = task && !fixed && task.rhythm !== null ? task.rhythm : 7;
  const isOwn = !RHYTHMS.includes(days);
  const distance = h(
    "select",
    { onchange: () => update() },
    RHYTHMS.map((count) => option(count, format.rhythm({ rhythm: count }), days)),
    h("option", { value: "own", selected: isOwn }, "Eigener Abstand in Tagen …"),
  );
  const distanceField = field("In welchem Abstand?", distance, "Zählt ab dem letzten Abhaken.");
  const own = h("input", { type: "number", inputMode: "numeric", min: 1, max: 3650, value: days, ariaLabel: "Abstand in Tagen" });

  const read = () => {
    const weekly = mode.value === "weeks";
    if (weekly || mode.value === "months") {
      return {
        rhythm: Number((weekly ? weeks : months).value),
        weekdays: weekly ? boxes.filter((box) => box.checked).map((box) => Number(box.value)) : [],
        month_day: weekly ? null : Number(monthDay.value),
      };
    }
    return { rhythm: mode.value === "" ? null : Number(distance.value === "own" ? own.value : distance.value), weekdays: [], month_day: null };
  };

  const update = () => {
    const { rhythm, weekdays: chosenDays, month_day: day } = read();
    const weekly = mode.value === "weeks";
    weekdays.hidden = weeksField.hidden = !weekly;
    monthDayField.hidden = monthsField.hidden = mode.value !== "months";
    shortMonths.hidden = day !== 29 && day !== 30;
    distanceField.hidden = mode.value !== "days";
    own.hidden = own.disabled = mode.value !== "days" || distance.value !== "own";
    own.required = !own.hidden;
    const dates = chosenDays.length || day ? nextDates(rhythm, chosenDays, day) : [];
    startsField.hidden = dates.length < 2;
    const same = dates.map(isoDay).find((value) => wanted && (turn(value, weekly) - turn(wanted, weekly)) % rhythm === 0);
    starts.replaceChildren(...dates.map((date) => option(isoDay(date), format.date(date, !weekly), same)));
  };
  update();

  return {
    elements: [field("Wie oft?", mode), weekdays, monthDayField, weeksField, monthsField, startsField, distanceField, own],
    read: () => {
      const values = read();
      if (mode.value === "weeks" && !values.weekdays.length) throw new Error("Bitte mindestens einen Wochentag auswählen");
      return { ...values, starts: starts.value || null };
    },
  };
}

// place ist der Raum, nach dem die Liste gerade gefiltert ist.
export function editTask(task, state, reload, place = "") {
  const name = h("input", { type: "text", required: true, maxLength: 80, value: task?.title ?? "" });
  const symbol = symbolPicker(task?.symbol ?? "");
  const minutes = minutesInput(task?.effort ?? 15);

  const rhythm = rhythmFields(task);

  const chosen = task?.places ?? [place].filter(Boolean);
  const names = [...new Set([...state.rooms, ...state.tasks.flatMap((item) => item.places)])];
  const boxes = names.map((item) => h("input", { type: "checkbox", value: item, checked: chosen.includes(item) }));
  const roomBoxes = boxes.slice(0, state.rooms.length);
  const newPlace = h("input", { type: "text", maxLength: 100 });
  const chips = (label, items) =>
    items.length > 0 && h("div", {}, h("small", { className: "muted" }, label), h("div", { className: "chips" }, items.map((box) => h("label", {}, box, box.value))));
  const allRooms = h("button", { type: "button", className: "link", onclick: () => {
    const all = roomBoxes.every((box) => box.checked);
    for (const box of roomBoxes) box.checked = !all;
  } }, "Alle Räume an oder aus");
  const places = h(
    "fieldset",
    { className: "field" },
    h("legend", {}, "Räume oder Bereiche"),
    chips("Aus Home Assistant", roomBoxes),
    roomBoxes.length > 1 && allRooms,
    chips("Eigene Bereiche", boxes.slice(state.rooms.length)),
  );

  const month = (chosen, label) => format.MONTHS.map((name, index) => h("option", { value: index + 1, selected: index + 1 === chosen }, label(name)));
  const seasonStart = h(
    "select",
    { onchange: () => toggle() },
    h("option", { value: "" }, "Das ganze Jahr"),
    month(task?.season?.[0], (name) => `Ab ${name}`),
  );
  const seasonEnd = h("select", { ariaLabel: "Letzter Monat der Saison" }, month(task?.season?.[1] ?? 10, (name) => `Bis Ende ${name}`));

  const toggle = () => {
    seasonEnd.hidden = seasonStart.value === "";
  };
  toggle();

  const archive = async () => {
    try {
      await api("POST", `tasks/${task.id}/archive`);
    } catch (problem) {
      return showToast(problem.message);
    }
    dialog.close();
    await reload();
    showToast(`${task.title} archiviert`, {
      label: "Rückgängig",
      run: async () => {
        await api("POST", `tasks/${task.id}/restore`).catch((problem) => showToast(problem.message));
        await reload();
      },
    });
  };

  openForm(
    task ? "Aufgabe bearbeiten" : "Neue Aufgabe",
    [
      field("Name", name),
      symbol.element,
      rhythm.elements,
      field("Saison", seasonStart),
      seasonEnd,
      field("Üblicher Aufwand in Minuten", minutes, "Eine Minute gibt einen Punkt."),
      names.length > 0 && places,
      field("Neuer Bereich", newPlace, "Für alles, was kein Raum in Home Assistant ist, etwa „Wäsche“."),
    ],
    "Speichern",
    async () => {
      await api(task ? "PUT" : "POST", task ? `tasks/${task.id}` : "tasks", {
        title: name.value,
        symbol: symbol.read(),
        effort: Number(minutes.value),
        ...rhythm.read(),
        season: seasonStart.value === "" ? null : [Number(seasonStart.value), Number(seasonEnd.value)],
        places: [...boxes.filter((box) => box.checked).map((box) => box.value), newPlace.value.trim()].filter(Boolean),
      });
      await reload();
    },
    task
      ? h("button", { type: "button", className: "link danger", onclick: archive }, "Aufgabe archivieren")
      : h("button", { type: "button", className: "link", onclick: () => openStarter(reload).catch((problem) => showToast(problem.message)) }, "Aus dem Startset wählen"),
  );
}

export function openImport(reload) {
  const file = h("input", { type: "file", accept: ".json,application/json", required: true });
  openForm(
    "Daten importieren",
    [
      field("Export-Datei", file),
      h("p", {}, "Der Import ersetzt alle Aufgaben, Einträge, Personen, Bilder und Einstellungen für alle."),
      h("p", { className: "muted" }, "Der jetzige Stand wird vorher gesichert. Du findest ihn danach in den Einstellungen."),
    ],
    "Alles ersetzen",
    async () => {
      let data;
      try {
        data = JSON.parse(await file.files[0].text());
      } catch {
        throw new Error("Diese Datei ist kein Export dieser App");
      }
      await api("POST", "import", data);
      await reload();
      showToast("Daten importiert");
    },
  );
}

export async function openStarter(reload) {
  const { packs } = await api("GET", "starter-set");
  const boxes = [];
  const groups = packs.map((pack) => {
    const own = pack.tasks.map((task) => h("input", { type: "checkbox", value: task.title, checked: pack.chosen && !task.known, disabled: task.known }));
    boxes.push(...own);
    const free = own.filter((box) => !box.disabled);
    const all = h("input", { type: "checkbox", disabled: !free.length, onchange: () => { for (const box of free) box.checked = all.checked; } });
    const update = () => {
      const count = free.filter((box) => box.checked).length;
      all.checked = count > 0 && count === free.length;
      all.indeterminate = count > 0 && count < free.length;
    };
    update();
    return h(
      "fieldset",
      { className: "pack", onchange: update },
      h("legend", {}, h("label", {}, all, pack.title)),
      pack.tasks.map((task, index) => {
        const details = [format.rhythm(task), format.minutes(task.effort), task.season && format.season(task.season), format.places(task.rooms)];
        return h(
          "label",
          {},
          own[index],
          h("span", { className: "text" }, `${task.symbol} ${task.title}`, h("span", { className: "meta" }, task.known ? "Gibt es schon" : details.filter(Boolean).join(" · "))),
        );
      }),
    );
  });
  openForm(
    "Startset",
    [
      h("p", { className: "muted" }, "Die ersten Termine verteilt die App, damit nicht alles auf einmal dran ist. Ändern könnt ihr später alles."),
      groups,
    ],
    "Übernehmen",
    async () => {
      await api("POST", "starter-set", { titles: boxes.filter((box) => box.checked).map((box) => box.value) });
      await reload();
    },
  );
}
