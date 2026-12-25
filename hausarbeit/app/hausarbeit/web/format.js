const dayName = new Intl.DateTimeFormat("de-DE", { weekday: "long", day: "numeric", month: "long" });
const dayNameWithYear = new Intl.DateTimeFormat("de-DE", { day: "numeric", month: "long", year: "numeric" });
const clockTime = new Intl.DateTimeFormat("de-DE", { hour: "2-digit", minute: "2-digit" });

export const time = (iso) => clockTime.format(new Date(iso));

export function day(iso) {
  const date = new Date(iso);
  const today = new Date();
  const yesterday = new Date();
  yesterday.setDate(today.getDate() - 1);
  if (date.toDateString() === today.toDateString()) return "Heute";
  if (date.toDateString() === yesterday.toDateString()) return "Gestern";
  return (date.getFullYear() === today.getFullYear() ? dayName : dayNameWithYear).format(date);
}

export function minutes(count) {
  if (count < 60) return `${count} Min.`;
  const rest = count % 60;
  return `${Math.floor(count / 60)} Std.${rest ? ` ${rest} Min.` : ""}`;
}

export function due(task) {
  if (task.due_in === null) {
    if (task.done_days_ago === null) return "Noch nie erledigt";
    if (task.done_days_ago === 0) return "Heute erledigt";
    return task.done_days_ago === 1 ? "Gestern erledigt" : `Vor ${task.done_days_ago} Tagen erledigt`;
  }
  if (task.due_in < -1) return `Seit ${-task.due_in} Tagen fällig`;
  if (task.due_in === -1) return "Seit gestern fällig";
  if (task.due_in === 0) return "Heute fällig";
  if (task.due_in === 1) return "Morgen fällig";
  return `In ${task.due_in} Tagen`;
}

// Der 29. Februar ist wählbar, in anderen Jahren gilt der 28.
export const monthLength = (month) => new Date(2024, month, 0).getDate();

export const WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];

const every = (count, one, many) => (count === 1 ? one : `Alle ${count} ${many}`);

export function rhythm({ rhythm: days, weekdays, month_day: monthDay, starts }) {
  if (weekdays?.length) {
    if (days === 1 && weekdays.length === 7) return "Jeden Tag";
    if (days === 1 && weekdays.length === 1) return `Jeden ${WEEKDAYS[weekdays[0]]}`;
    const names = weekdays.length === 1 ? WEEKDAYS[weekdays[0]] : weekdays.map((day) => WEEKDAYS[day].slice(0, 2)).join(", ").replace(/, (?=[^,]*$)/, " und ");
    return `${every(days, "Jede Woche", "Wochen")} am ${names}`;
  }
  if (monthDay) {
    const last = monthDay === 31;
    if (days === 12) {
      const month = Number(starts.slice(5, 7));
      return `Jedes Jahr am ${Math.min(monthDay, monthLength(month))}. ${MONTHS[month - 1]}`;
    }
    return `${every(days, "Jeden Monat", "Monate")} am ${last ? "letzten Tag" : `${monthDay}.`}`;
  }
  if (days === null) return "Bei Bedarf";
  return every(days, "Jeden Tag", "Tage");
}

export const places = (names) => (names.length < 3 ? names.join(", ") : `${names.length} Räume`);

export const MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];

export const season = ([start, end]) => (start === end ? `Nur im ${MONTHS[start - 1]}` : `${MONTHS[start - 1]} bis ${MONTHS[end - 1]}`);

// Wert für <input type="datetime-local"> in der Zeitzone des Geräts.
export function inputTime(date) {
  const shifted = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return shifted.toISOString().slice(0, 16);
}
