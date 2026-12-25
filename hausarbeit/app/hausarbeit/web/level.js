import { achievements } from "./achievements.js";
import { api, asset } from "./api.js";
import { field, openForm } from "./dialogs.js";
import { h } from "./dom.js";
import * as format from "./format.js";

const SIDE = 256; // Pixel, größere Bilder werden verkleinert
const STEPS = [15, 40, 75]; // Minuten, ab denen die nächste Farbstufe beginnt
const DAY = 86400000;
const WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const number = new Intl.NumberFormat("de-DE");
// Tage kommen als „2026-12-23“ vom Server und werden durchgehend in UTC gerechnet.
const dayText = new Intl.DateTimeFormat("de-DE", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });
const shortMonth = new Intl.DateTimeFormat("de-DE", { month: "short", timeZone: "UTC" });
const longMonth = new Intl.DateTimeFormat("de-DE", { month: "long", timeZone: "UTC" });
// Zwei Ranglisten mit eigenen Leveln und Figuren.
const BOARDS = {
  month: { now: (day) => longMonth.format(day), past: "Frühere Monate", period: (name) => monthAndYear.format(new Date(name)), figures: "Deine Figuren im Monat" },
  year: { now: (day) => String(day.getUTCFullYear()), past: "Frühere Jahre", period: (name) => name, figures: "Deine Figuren im Jahr" },
};
const monthAndYear = new Intl.DateTimeFormat("de-DE", { month: "long", year: "numeric", timeZone: "UTC" });

const iso = (date) => date.toISOString().slice(0, 10);
const shift = (date, days) => new Date(date.getTime() + days * DAY);
const weekday = (date) => (date.getUTCDay() + 6) % 7; // Montag ist 0

function figure(stats, slot, title) {
  const added = stats.images[slot];
  const path = added ? `api/images/${slot}?v=${encodeURIComponent(added)}` : `figures/${slot}.png`;
  return h("img", { className: "figure", src: asset(path), alt: title });
}

function segments(name, options, selected, choose) {
  return h(
    "div",
    { className: "segments" },
    options.map(([value, label]) =>
      h("button", { type: "button", id: `${name}-${value}`, "aria-pressed": String(value === selected), onclick: () => choose({ [name]: value }) }, label)),
  );
}

const boardSwitch = (stats, board, choose) =>
  segments("board", Object.entries(BOARDS).map(([name, { now }]) => [name, now(new Date(stats.today))]), board, choose);

export function hero(stats, person, board) {
  const { stages } = stats.boards[board];
  const me = person.ranks[board];
  const share = Math.round((100 * (me.points - me.level_start)) / (me.level_end - me.level_start));
  const nextStage = stages[me.stage + 1];
  const missing = number.format(me.level_end - me.points);
  return h(
    "div",
    { className: "hero" },
    figure(stats, stages[me.stage].slot, ""),
    h(
      "div",
      {},
      h("strong", {}, stages[me.stage].title),
      h("div", { className: "muted" }, `Level ${me.level} · ${number.format(me.points)} Punkte`),
      h("div", { className: "progress", style: `--p:${share}%` }),
      h("small", { className: "muted" }, `Noch ${missing} bis Level ${me.level + 1}${nextStage?.level === me.level + 1 ? " und zum neuen Bild" : ""}`),
    ),
  );
}

export function ranking(stats, choice, actions) {
  const { board } = choice;
  const { stages, past } = stats.boards[board];
  const value = (person) => person.ranks[board].points;
  const list = [...stats.persons].sort((a, b) => value(b) - value(a));
  const best = value(list[0]);
  const rank = (person) => 1 + list.filter((other) => value(other) > value(person)).length;
  const meta = (person) => {
    if (value(person) < best) return `${number.format(best - value(person))} Punkte dahinter`;
    if (!best) return "Noch keine Punkte";
    const second = value(list[1] ?? person);
    if (second === best) return list.length > 1 ? "Gleichstand" : "Führt";
    return `Führt mit ${number.format(best - second)} Punkten`;
  };
  const cups = ({ ranks }) => {
    const count = ranks[board].cups;
    return count > 0 && ` · ${count} ${count === 1 ? "Pokal" : "Pokale"}`;
  };
  return [
    h("h2", {}, choice.ownSwitch ? "Rangliste" : `Rangliste ${BOARDS[board].now(new Date(stats.today))}`),
    choice.ownSwitch && boardSwitch(stats, board, actions.choose),
    h("ul", {}, list.map((person) =>
      h(
        "li",
        { className: "task rank" },
        h("b", {}, rank(person)),
        figure(stats, stages[person.ranks[board].stage].slot, stages[person.ranks[board].stage].title),
        h("span", { className: "text" }, h("strong", {}, person.name), h("span", { className: "meta" }, meta(person), cups(person))),
        h("span", { className: "points" }, number.format(value(person))),
      ))),
    past.length > 0 && pastPeriods(stats, board, choice.past, actions.remember),
  ];
}

function pastPeriods(stats, board, open, remember) {
  const { past, cup } = stats.boards[board];
  const names = new Map(stats.persons.map((person) => [person.id, person.name]));
  return h(
    "details",
    { className: "past", open, ontoggle: (event) => remember({ past: event.target.open }) },
    h("summary", {}, BOARDS[board].past),
    h("ul", {}, past.map(({ period, points: sums, winners }) => {
      const points = Object.entries(sums).sort((a, b) => b[1] - a[1]);
      return h(
        "li",
        { className: "task rank" },
        figure(stats, cup, "Pokal"),
        h(
          "span",
          { className: "text" },
          h("strong", {}, `${BOARDS[board].period(period)}: ${winners.map((id) => names.get(id)).join(" und ")}`),
          h("span", { className: "meta" }, points.map(([id, count]) => `${names.get(Number(id))} ${number.format(count)}`).join(" · ")),
        ),
      );
    })),
  );
}

// Ein Jahr Monat für Monat. Ein Tipp auf einen Monat zeigt den Stand und die Figur von damals.
function yearHistory(stats, choice, choose) {
  const thisMonth = stats.today.slice(0, 7);
  const years = [...new Set([...stats.history.map(({ month }) => month.slice(0, 4)), thisMonth.slice(0, 4)])].sort();
  const year = choice.month?.slice(0, 4) ?? years.at(-1);
  const months = Array.from({ length: 12 }, (_, index) => `${year}-${String(index + 1).padStart(2, "0")}`);
  const entries = new Map(stats.history.map((entry) => [entry.month, entry]));
  const known = months.filter((month) => entries.has(month));
  const selected = choice.month ?? thisMonth;
  const top = Math.max(1, ...known.flatMap((month) => Object.values(entries.get(month).points)));
  // Nach einem Monat ohne Einträge gilt der Stand vom letzten davor.
  const total = entries.get(known.findLast((month) => month <= selected))?.total ?? {};
  const points = entries.get(selected)?.points ?? {};
  const { stages } = stats.boards.year;
  const stageAt = (value) => stages.findLast((stage) => value >= stage.points);
  const list = [...stats.persons].sort((a, b) => (total[b.id] ?? 0) - (total[a.id] ?? 0));
  const step = (offset, label, sign) => {
    const target = years[years.indexOf(year) + offset];
    const month = target && (target === years.at(-1) ? thisMonth : `${target}-12`);
    return h("button", { type: "button", id: `year${offset}`, ariaLabel: label, disabled: !target, onclick: () => choose({ month }) }, sign);
  };
  return [
    h(
      "div",
      { className: "year-head" },
      h("h2", {}, `${year} Monat für Monat`),
      years.length > 1 && [step(-1, "Vorheriges Jahr", "‹"), step(1, "Nächstes Jahr", "›")],
    ),
    h("div", { className: "year" }, months.map((month) => {
      const values = entries.get(month)?.points ?? {};
      const name = longMonth.format(new Date(month));
      const text = stats.persons.map((person) => `${person.name} ${number.format(values[person.id] ?? 0)}`).join(", ");
      return h(
        "button",
        { type: "button", id: `month-${month}`, disabled: month > thisMonth, ariaLabel: `${name}: ${text}`, "aria-pressed": String(month === selected), onclick: () => choose({ month }) },
        h("span", { className: "bars" }, stats.persons.map((person) =>
          h("i", { className: `c${person.color}`, style: `height:${(100 * (values[person.id] ?? 0)) / top}%` }))),
        h("span", { className: "short" }, name.slice(0, 1)),
      );
    })),
    h("ul", { ariaLive: "polite" }, list.map((person) => {
      const stage = stageAt(total[person.id] ?? 0);
      return h(
        "li",
        { className: "task rank" },
        figure(stats, stage.slot, stage.title),
        h(
          "span",
          { className: "text" },
          h("strong", { className: `person c${person.color}` }, person.name),
          h("span", { className: "meta" }, `${number.format(points[person.id] ?? 0)} Punkte im ${longMonth.format(new Date(selected))}`),
        ),
        h("span", { className: "points" }, number.format(total[person.id] ?? 0), h("small", {}, selected === thisMonth ? "Stand heute" : `Stand Ende ${shortMonth.format(new Date(selected))}`)),
      );
    })),
  ];
}

// Wie sich die Arbeit in dieser Woche oder diesem Monat verteilt, gemessen in Minuten.
function shares(stats, period, choose) {
  const today = new Date(stats.today);
  const start = period === "week" ? iso(shift(today, -weekday(today))) : `${stats.today.slice(0, 7)}-01`;
  const sums = stats.persons.map((person) => {
    const days = Object.entries(stats.days).filter(([day]) => day >= start);
    return [person, days.reduce((sum, [, minutes]) => sum + (minutes[person.id] ?? 0), 0)];
  });
  const total = sums.reduce((sum, [, minutes]) => sum + minutes, 0);
  return [
    h("h2", {}, "Wer macht wie viel?"),
    segments("period", [["week", "Diese Woche"], ["month", "Dieser Monat"]], period, choose),
    total
      ? [
          h("div", { className: "share", ariaHidden: "true" }, sums.filter(([, minutes]) => minutes).map(([person, minutes]) =>
            h("i", { className: `c${person.color}`, style: `flex:${minutes}` }))),
          h("ul", { className: "share-list" }, sums.map(([person, minutes]) =>
            h("li", {}, h("span", { className: `person c${person.color}` }, person.name), `${format.minutes(minutes)} · ${Math.round((100 * minutes) / total)} %`))),
        ]
      : h("p", { className: "muted" }, "In diesem Zeitraum ist noch nichts eingetragen."),
  ];
}

// Eine Spalte je Woche, eine Zeile je Wochentag, die neueste Woche steht rechts.
export function heatmap(stats, who, choose) {
  const today = new Date(stats.today);
  const first = shift(today, -weekday(today) - (stats.weeks - 1) * 7);
  const info = h("span", { id: "heat-info", ariaLive: "polite" }, "Tippe auf einen Tag");
  const months = [];
  const cells = [];
  let active = 0;
  for (let index = 0, day = first; day <= today; day = shift(first, ++index)) {
    const minutes = stats.days[iso(day)] ?? {};
    const sum = who === "all" ? Object.values(minutes).reduce((a, b) => a + b, 0) : minutes[who] ?? 0;
    const step = sum ? 1 + STEPS.filter((limit) => sum >= limit).length : 0;
    const text = `${dayText.format(day)}: ${sum ? format.minutes(sum) : "nichts eingetragen"}`;
    if (sum) active++;
    cells.push(h("i", { className: `s${step}${iso(day) === stats.today ? " today" : ""}`, title: text, onclick: () => { info.textContent = text; } }));
    const week = Math.floor(index / 7);
    if (day.getUTCDate() === 1 && week < stats.weeks - 1) {
      months.push(h("span", { style: `grid-column:${week + 1} / span 3` }, shortMonth.format(day)));
    }
  }
  return [
    h("h2", {}, "Aktivität"),
    segments("who", [["all", "Alle"], ...stats.persons.map((person) => [String(person.id), person.name])], who, choose),
    h(
      "div",
      { className: "heat" },
      h("div", { className: "months" }, months),
      h("div", { className: "weekdays" }, ["Mo", "Mi", "Fr", "So"].map((name) => h("span", {}, name))),
      h("div", { className: "cells", role: "img", ariaLabel: `An ${active} Tagen in den letzten ${stats.weeks} Wochen wurde etwas erledigt` }, cells),
    ),
    h(
      "div",
      { className: "legend" },
      info,
      h("span", { className: "scale" }, "wenig ", [1, 2, 3, 4].map((step) => h("i", { className: `s${step}` })), " viel"),
    ),
  ];
}

// Durchschnittliche Minuten je Wochentag. Gezählt wird ab dem ersten Eintrag, sonst wären neue Haushalte viel zu niedrig.
function weekdays(stats) {
  if (!stats.since) return [];
  const today = new Date(stats.today);
  const sums = WEEKDAYS.map(() => ({ days: 0, minutes: {} }));
  for (let day = new Date(stats.since); day <= today; day = shift(day, 1)) {
    const sum = sums[weekday(day)];
    sum.days++;
    for (const [id, minutes] of Object.entries(stats.days[iso(day)] ?? {})) sum.minutes[id] = (sum.minutes[id] ?? 0) + minutes;
  }
  const average = (sum, person) => Math.round((sum.minutes[person.id] ?? 0) / Math.max(1, sum.days));
  const top = Math.max(1, ...sums.flatMap((sum) => stats.persons.map((person) => average(sum, person))));
  return [
    h("h2", {}, "Wochentage"),
    h("p", { className: "note" }, `Minuten pro Tag im Durchschnitt, höchstens die letzten ${stats.weeks} Wochen`),
    h("div", { className: "week" }, sums.map((sum, index) =>
      h(
        "div",
        {},
        h("div", { className: "columns" }, stats.persons.map((person) =>
          h("span", { className: `column c${person.color}` }, h("b", {}, average(sum, person)), h("i", { style: `height:${(100 * average(sum, person)) / top}%` })))),
        WEEKDAYS[index],
      ))),
    h("div", { className: "legend" }, h("span", {}, stats.persons.map((person) => h("span", { className: `person c${person.color}` }, person.name)))),
  ];
}

function collection(stats, me, board, openUpload) {
  const best = me.ranks[board].best_stage;
  return [
    h("h2", {}, BOARDS[board].figures),
    h("div", { className: "stages" }, stats.boards[board].stages.map((stage, index) =>
      h(
        "div",
        {},
        index <= best ? figure(stats, stage.slot, "") : h("div", { className: "figure", ariaHidden: "true" }, "?"),
        h("span", {}, index <= best ? stage.title : `Ab Level ${stage.level}`),
      ))),
    h("button", { type: "button", id: "images", onclick: openUpload }, "Eigene Bilder"),
  ];
}

export function renderLevel(stats, myId, choice, actions) {
  const me = stats.persons.find((person) => person.id === myId);
  return [
    h("div", { className: "board" }, boardSwitch(stats, choice.board, actions.choose)),
    hero(stats, me, choice.board),
    ranking(stats, choice, actions),
    choice.board === "year" && yearHistory(stats, choice, actions.choose),
    achievements(stats),
    shares(stats, choice.period, actions.choose),
    heatmap(stats, choice.who, actions.choose),
    weekdays(stats),
    collection(stats, me, choice.board, actions.images),
  ].flat(Infinity);
}

// Kleine Bilder bleiben Pixel für Pixel erhalten, größere werden auf 256 Pixel verkleinert.
async function toPng(file) {
  let bitmap;
  try {
    bitmap = await createImageBitmap(file);
  } catch {
    throw new Error(`${file.name} ist kein Bild`);
  }
  const scale = Math.min(1, SIDE / Math.max(bitmap.width, bitmap.height));
  const canvas = h("canvas", {
    width: Math.max(1, Math.round(bitmap.width * scale)),
    height: Math.max(1, Math.round(bitmap.height * scale)),
  });
  const context = canvas.getContext("2d");
  context.imageSmoothingQuality = "high";
  context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/png").split(",")[1];
}

// „04-besenknappe.png“ gehört zur vierten Stufe, „pokal.png“ zum Pokal.
function slotOf(name, { stages, cup }) {
  if (/pokal/i.test(name)) return cup;
  return stages[Number(name.match(/^\D*(\d{1,2})(?!\d)/)?.[1]) - 1]?.slot;
}

export function openImages(stats, name, reload) {
  const board = stats.boards[name];
  const chosen = new Map();
  const status = h("p", { role: "status", className: "muted" });
  const tiles = new Map([...board.stages, { title: "Pokal", slot: board.cup }].map(({ title, slot }) => {
    const tile = h(
      "label",
      {},
      figure(stats, slot, ""),
      h("span", {}, title),
      h("input", { type: "file", accept: "image/*", ariaLabel: `Bild für ${title}`, onchange: (event) => choose(slot, event.target.files[0]) }),
    );
    return [slot, tile];
  }));

  const choose = async (slot, file) => {
    if (!file) return true;
    try {
      const png = await toPng(file);
      chosen.set(slot, png);
      tiles.get(slot).querySelector(".figure").replaceWith(h("img", { className: "figure", src: `data:image/png;base64,${png}`, alt: "" }));
      status.textContent = chosen.size === 1 ? "1 neues Bild ausgewählt" : `${chosen.size} neue Bilder ausgewählt`;
      return true;
    } catch (error) {
      status.textContent = error.message;
      return false;
    }
  };

  const several = h("input", {
    type: "file",
    accept: "image/*",
    multiple: true,
    onchange: async () => {
      const unknown = [];
      for (const file of several.files) {
        const slot = slotOf(file.name, board);
        if (!slot) unknown.push(file.name);
        else if (!(await choose(slot, file))) return;
      }
      if (unknown.length) status.textContent = `Ohne Nummer im Namen: ${unknown.join(", ")}. Tippe dafür auf den passenden Platz.`;
    },
  });

  openForm(
    `Eigene Bilder: ${name === "month" ? "Monat" : "Jahr"}`,
    [
      field("Mehrere auf einmal", several, "Die Nummer im Dateinamen bestimmt den Platz, etwa 04.png. Der Pokal heißt pokal.png."),
      h("p", { className: "muted" }, "Oder tippe auf einen einzelnen Platz:"),
      h("div", { className: "stages" }, [...tiles.values()]),
      status,
    ],
    "Speichern",
    async () => {
      for (const [slot, png] of chosen) await api("PUT", `images/${slot}`, { png });
      await reload();
    },
    Object.keys(stats.images).length > 0 &&
      h("button", { type: "button", className: "link", onclick: async () => {
        try {
          await api("DELETE", "images");
          document.querySelector("#dialog").close();
          await reload();
        } catch (error) {
          status.textContent = error.message;
        }
      } }, "Alle eigenen Bilder entfernen"),
  );
}
