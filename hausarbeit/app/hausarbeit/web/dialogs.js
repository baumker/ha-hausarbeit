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

const option = (value, label, chosen) => h("option", { value, selected: value === chosen }, label);
const isoDay = (date) => format.inputTime(date).slice(0, 10);
const inDays = (count) => {
  const now = new Date();
  return isoDay(new Date(now.getFullYear(), now.getMonth(), now.getDate() + count, 12));
};

// Der nächste Termin im Jahr, frühestens heute. Den 29. Februar kürzt die App in anderen Jahren selbst.
function nextInYear(month, day) {
  const today = isoDay(new Date());
  const inYear = (year) => isoDay(new Date(year, month - 1, Math.min(day, new Date(year, month, 0).getDate()), 12));
  const thisYear = inYear(new Date().getFullYear());
  return thisYear >= today ? thisYear : inYear(new Date().getFullYear() + 1);
}

function modeOf({ rhythm, weekdays, month_day: monthDay }) {
  if (weekdays.length) return rhythm === 1 ? "week" : "old";
  if (monthDay) return { 1: "month", 12: "year" }[rhythm] ?? "old";
  return rhythm === null ? "old" : "days";
}

// onMode erfährt, welche Art gewählt ist.
function rhythmFields(task, onMode) {
  const before = task ? modeOf(task) : "week";
  const modes = [
    // Frühere Versionen konnten mehr. Solche Aufgaben bleiben so, bis jemand etwas anderes wählt.
    before === "old" && ["old", `Wie bisher: ${format.rhythm(task)}`],
    ["week", "Jede Woche"],
    ["month", "Jeden Monat"],
    ["year", "Jedes Jahr"],
    ["days", "Alle X Tage"],
  ].filter(Boolean);
  const radios = modes.map(([value]) => h("input", { type: "radio", name: "mode", value, checked: value === before, onchange: () => update() }));
  const mode = () => radios.find((radio) => radio.checked).value;

  const now = new Date();
  const picked = before === "week" && task ? task.weekdays : [(now.getDay() + 6) % 7];
  const boxes = format.WEEKDAYS.map((name, index) => h("input", { type: "checkbox", value: index, checked: picked.includes(index), ariaLabel: name }));
  const week = h(
    "fieldset",
    {},
    h("legend", {}, "An welchen Tagen?"),
    h("div", { className: "days" }, boxes.map((box, index) => h("label", {}, box, h("span", {}, format.WEEKDAYS[index].slice(0, 2))))),
  );

  const monthDay = h(
    "select",
    {},
    Array.from({ length: 31 }, (_, index) => option(index + 1, index === 30 ? "Am letzten Tag" : `Am ${index + 1}.`, before === "month" ? task.month_day : now.getDate())),
  );
  const monthly = field("An welchem Tag?", monthDay);

  const yearly = before === "year";
  const month = h(
    "select",
    { ariaLabel: "Monat", onchange: () => fillDays() },
    format.MONTHS.map((name, index) => option(index + 1, name, yearly ? Number(task.starts.slice(5, 7)) : now.getMonth() + 1)),
  );
  const day = h("select", { ariaLabel: "Tag" });
  const fillDays = (wanted = Number(day.value)) => {
    const length = format.monthLength(Number(month.value));
    day.replaceChildren(...Array.from({ length }, (_, index) => option(index + 1, `${index + 1}.`, Math.min(wanted, length))));
  };
  fillDays(yearly ? task.month_day : now.getDate());
  const year = h("fieldset", {}, h("legend", {}, "An welchem Tag?"), h("div", { className: "pair" }, day, month));

  // Ohne eigene Wahl zählt der erste Tag weiter ab dem letzten Abhaken.
  const doneAgo = task?.done_days_ago ?? null;
  const oldCount = before === "days" && task ? task.rhythm : null;
  let chosen = false;
  const count = h("input", { type: "number", inputMode: "numeric", min: 1, max: 3650, value: oldCount ?? 14, oninput: () => suggest() });
  const first = h("input", { type: "date", min: inDays(0), max: inDays(3650), onchange: () => { chosen = true; } });
  const suggest = () => {
    if (chosen) return;
    const same = Number(count.value) === oldCount;
    const wait = same ? task.due_in : doneAgo !== null ? Number(count.value) - doneAgo : oldCount ? task.due_in : 0;
    first.value = inDays(Math.min(3650, Math.max(0, wait)));
  };
  suggest();
  const days = h(
    "div",
    { className: "pair" },
    field("Alle wie viele Tage?", count),
    field(doneAgo === null ? "Erster Tag" : "Nächster Tag", first),
  );
  const daysHint = h("small", { className: "muted" }, "Danach zählen die Tage ab dem letzten Abhaken.");

  const update = () => {
    week.hidden = mode() !== "week";
    monthly.hidden = mode() !== "month";
    year.hidden = mode() !== "year";
    days.hidden = daysHint.hidden = mode() !== "days";
    // Versteckte Felder dürfen das Speichern nicht blockieren.
    for (const input of [count, first]) {
      input.disabled = days.hidden;
      input.required = !days.hidden;
    }
    onMode(mode());
  };

  return {
    elements: [
      h("fieldset", {}, h("legend", {}, "Wie oft?"), h("div", { className: "modes" }, radios.map((radio, index) => h("label", {}, radio, h("span", {}, modes[index][1]))))),
      week,
      monthly,
      year,
      days,
      daysHint,
    ],
    update,
    mode,
    read: () => {
      if (mode() === "old") return { rhythm: task.rhythm, weekdays: task.weekdays, month_day: task.month_day };
      if (mode() === "week") {
        const weekdays = boxes.filter((box) => box.checked).map((box) => Number(box.value));
        if (!weekdays.length) throw new Error("Bitte mindestens einen Wochentag auswählen");
        return { rhythm: 1, weekdays, month_day: null };
      }
      if (mode() === "month") return { rhythm: 1, weekdays: [], month_day: Number(monthDay.value) };
      if (mode() === "year") {
        return { rhythm: 12, weekdays: [], month_day: Number(day.value), starts: nextInYear(Number(month.value), Number(day.value)) };
      }
      const rhythm = Number(count.value);
      const plan = chosen || (doneAgo === null && rhythm !== oldCount);
      return { rhythm, weekdays: [], month_day: null, starts: plan ? first.value : null };
    },
  };
}

// place ist der Raum, nach dem die Liste gerade gefiltert ist.
export function editTask(task, state, reload, place = "") {
  const name = h("input", { type: "text", required: true, maxLength: 80, value: task?.title ?? "" });
  const symbol = symbolPicker(task?.symbol ?? "");
  const minutes = minutesInput(task?.effort ?? 15);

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

  const seasonField = field("Saison", seasonStart);

  const toggle = () => {
    // Ein fester Tag im Jahr braucht keine Saison.
    seasonField.hidden = rhythm.mode() === "year";
    seasonEnd.hidden = seasonField.hidden || seasonStart.value === "";
  };
  const rhythm = rhythmFields(task, () => toggle());
  rhythm.update();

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
      seasonField,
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
        season: seasonField.hidden || seasonStart.value === "" ? null : [Number(seasonStart.value), Number(seasonEnd.value)],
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
