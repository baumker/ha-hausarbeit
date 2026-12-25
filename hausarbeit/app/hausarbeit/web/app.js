import { announce, badge } from "./achievements.js";
import { api } from "./api.js";
import { celebrate, tick } from "./celebrate.js";
import { editEntry, editTask, openStarter, openTask, restoreFocus } from "./dialogs.js";
import { showToast } from "./dom.js";
import { renderHistory } from "./history.js";
import { openImages, renderLevel } from "./level.js";
import { openSettings } from "./settings.js";
import { placesOf, renderTasks } from "./tasks.js";

const view = document.querySelector("#view");
const dialog = document.querySelector("#dialog");
const tabs = [...document.querySelectorAll("nav button")];

let state;
let tab = "tasks";
let place = "";
let restingOpen = false;
let stats;
let choice = { board: "month", who: "all", period: "week", past: false };
let settling;
let history = { entries: [], more: false, removed: false };

const historyPath = (before) =>
  `entries?removed=${history.removed ? 1 : 0}${before ? `&before=${encodeURIComponent(`${before.finished_at}_${before.id}`)}` : ""}`;

function render() {
  // Den gewählten Raum kann es nicht mehr geben, wenn seine letzte Aufgabe umgezogen ist.
  if (!placesOf(state).includes(place)) place = "";
  const content = {
    tasks: () => renderTasks(state, place, taskActions),
    history: () => renderHistory(history, state, historyActions),
    level: () => renderLevel(stats, state.me.id, choice, levelActions),
  }[tab]();
  view.replaceChildren(...content.filter(Boolean));
  view.querySelector('.places [aria-pressed="true"]')?.scrollIntoView({ inline: "center", block: "nearest" });
  for (const button of tabs) {
    if (button.dataset.tab === tab) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
}

async function reload() {
  clearTimeout(settling);
  state = await api("GET", "state");
  if (tab === "history") history = { ...history, ...(await api("GET", historyPath())) };
  if (tab === "level") stats = await api("GET", "stats");
  document.querySelector("#version").textContent = `Version ${state.version}`;
  document.querySelector("#add").hidden = false;
  document.querySelector("#settings").hidden = false;
  render();
}

// Fehler sollen immer sichtbar sein, auch wenn die Aktion keinen Dialog hat.
const guarded = (action) => async (...args) => {
  try {
    await action(...args);
  } catch (error) {
    showToast(error.message);
  }
};

// Die Liste ordnet sich erst neu, wenn kurz nichts mehr abgehakt wurde. So springt beim schnellen Abhaken nichts weg.
function announceDone(task, { id, earned }) {
  const check = document.querySelector(`#task-${task.id} ~ .check`);
  if (check) {
    check.classList.add("done");
    check.disabled = true;
  }
  celebrate(check);
  clearTimeout(settling);
  settling = setTimeout(guarded(reload), 900);
  showToast(announce(task.title, earned), {
    pictures: earned?.map(badge),
    label: "Rückgängig",
    run: guarded(async () => {
      await api("DELETE", `entries/${id}`);
      await reload();
    }),
  });
}

const taskActions = {
  open: (task) => openTask(task, state, { reload, onDone: announceDone }),
  add: () => editTask(null, state, reload, tab === "tasks" ? place : ""),
  choosePlace: (name) => {
    place = name;
    render();
    document.getElementById(`place-${name}`)?.focus({ preventScroll: true });
  },
  complete: async (task, button) => {
    button.disabled = true;
    tick();
    try {
      announceDone(task, await api("POST", "entries", { task: task.id }));
    } catch (error) {
      button.disabled = false;
      showToast(error.message);
    }
  },
  restore: guarded(async (task) => {
    await api("POST", `tasks/${task.id}/restore`);
    await reload();
  }),
  starterSet: guarded(() => openStarter(reload)),
  restingOpen: (open = restingOpen) => (restingOpen = open),
};

const historyActions = {
  edit: (entry) => editEntry(entry, state, reload),
  restore: guarded(async (entry) => {
    await api("POST", `entries/${entry.id}/restore`);
    await reload();
  }),
  showRemoved: guarded(async (removed) => {
    history = { entries: [], more: false, removed };
    await reload();
    document.querySelector("#removed")?.focus();
  }),
  more: guarded(async () => {
    const page = await api("GET", historyPath(history.entries.at(-1)));
    history = { ...history, more: page.more, entries: [...history.entries, ...page.entries] };
    render();
  }),
};

const levelActions = {
  choose: (change) => {
    const focused = document.activeElement?.id;
    choice = { ...choice, ...change };
    render();
    document.getElementById(focused)?.focus({ preventScroll: true });
  },
  remember: (change) => Object.assign(choice, change),
  images: () => openImages(stats, choice.board, reload),
};

document.querySelector("#add").addEventListener("click", taskActions.add);
document.querySelector("#settings").addEventListener("click", guarded(() => openSettings(reload)));
dialog.addEventListener("close", restoreFocus);
for (const button of tabs) {
  button.addEventListener("click", guarded(async () => {
    tab = button.dataset.tab;
    await reload();
    scrollTo(0, 0);
  }));
}

// Jemand anderes kann inzwischen etwas abgehakt haben, und um Mitternacht wechselt die Fälligkeit.
const refresh = guarded(async () => {
  const reading = tab === "history" && history.entries.length > 50;
  if (!document.hidden && !dialog.open && !reading) await reload();
});
document.addEventListener("visibilitychange", refresh);
setInterval(refresh, 60000);

try {
  await reload();
} catch (error) {
  view.textContent = `Die App konnte nicht geladen werden: ${error.message}`;
}
