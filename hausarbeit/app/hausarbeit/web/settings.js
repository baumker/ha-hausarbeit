import { api } from "./api.js";
import { field, openForm, openImport } from "./dialogs.js";
import { h } from "./dom.js";

const phoneName = (service) => service.replace("mobile_app_", "").replaceAll("_", " ");

export async function openSettings(reload) {
  const settings = await api("GET", "settings");
  const enabled = h("input", { type: "checkbox", id: "remind", checked: settings.reminder_time !== "", onchange: () => toggle() });
  const time = h("input", { type: "time", value: settings.reminder_time || "18:00" });
  const onlyHome = h("input", { type: "checkbox", checked: settings.only_home });
  const details = h(
    "div",
    { className: "field" },
    field("Uhrzeit", time),
    h("label", { className: "option" }, onlyHome, "Erst erinnern, wenn die Person zu Hause ist"),
  );
  const toggle = () => {
    details.hidden = !enabled.checked;
    time.required = enabled.checked;
  };
  toggle();

  const phones = new Map();
  const save = () =>
    api("PUT", "settings", {
      reminder_time: enabled.checked ? time.value : "",
      only_home: onlyHome.checked,
      phones: Object.fromEntries([...phones].map(([id, select]) => [id, select.value || null])),
    });

  const result = h("p", { role: "status", className: "muted" });
  const rows = settings.persons.map((person) => {
    const current = settings.phones[person.id];
    // Ein gespeichertes Handy bleibt wählbar, auch wenn Home Assistant es gerade nicht meldet.
    const services = [...new Set([...(settings.available ?? []), current].filter(Boolean))].sort();
    const select = h(
      "select",
      {},
      h("option", { value: "" }, "Kein Handy"),
      services.map((service) => h("option", { value: service, selected: service === current }, phoneName(service))),
    );
    phones.set(person.id, select);
    const test = h("button", { type: "button" }, "Testen");
    test.addEventListener("click", async () => {
      test.disabled = true;
      result.textContent = "Sende …";
      try {
        await save();
        await api("POST", `persons/${person.id}/test`);
        result.textContent = `Testnachricht an ${person.name} ist unterwegs.`;
      } catch (error) {
        result.textContent = error.message;
      } finally {
        test.disabled = false;
      }
    });
    return h("div", { className: "phone" }, field(person.name, select), test);
  });

  const problem = settings.available === null
    ? "Home Assistant ist gerade nicht erreichbar. Handys lassen sich deshalb nicht auswählen."
    : !settings.available.length
      ? "Home Assistant kennt noch kein Handy. Installiere dort die Companion-App und melde dich an."
      : !settings.connected && "Der „Erledigt“-Knopf wartet noch auf die Verbindung zu Home Assistant.";

  const cards = h("button", { type: "button", id: "cards" });
  const cardsResult = h("p", { role: "status", className: "muted" }, settings.cards === null
    ? "Home Assistant ist gerade nicht erreichbar."
    : "Zeigt Aufgaben, Level, Rangliste und Aktivität in euren Dashboards.");
  const labelCards = () => { cards.textContent = settings.cards ? "Karten entfernen" : "Karten einrichten"; };
  cards.disabled = settings.cards === null;
  cards.addEventListener("click", async () => {
    cards.disabled = true;
    try {
      await api(settings.cards ? "DELETE" : "POST", "cards");
      settings.cards = !settings.cards;
      cardsResult.textContent = settings.cards
        ? "Eingerichtet. Lade Home Assistant neu, dann stehen die Karten im Dashboard unter „Karte hinzufügen“."
        : "Entfernt. Karten, die noch in einem Dashboard liegen, kannst du dort löschen.";
      labelCards();
    } catch (error) {
      cardsResult.textContent = error.message;
    } finally {
      cards.disabled = false;
    }
  });
  labelCards();

  openForm(
    "Einstellungen",
    [
      h("label", { className: "option" }, enabled, "Jeden Tag an fällige Aufgaben erinnern"),
      details,
      h("h3", {}, "Handys"),
      problem && h("p", { className: "muted" }, problem),
      rows,
      h("p", { className: "muted" }, "Hier steht, wer die App schon einmal geöffnet hat."),
      result,
      h("h3", {}, "Dashboard-Karten"),
      cardsResult,
      cards,
      h("h3", {}, "Daten"),
      h("div", { className: "data" }, [
        h("a", { href: "api/export", download: "" }, "Alles exportieren"),
        settings.imported && h("a", { href: "api/export?vor-import=1", download: "" }, "Stand vor dem letzten Import"),
        h("button", { type: "button", onclick: () => openImport(reload) }, "Importieren"),
      ]),
    ],
    "Speichern",
    save,
  );
}
