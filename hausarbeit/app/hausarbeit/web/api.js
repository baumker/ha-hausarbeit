// Home Assistant bindet die App unter einer wechselnden Adresse ein. Karten laufen außerdem in einer fremden Seite,
// darum gehen alle Pfade von dieser Datei aus und nicht von der Seite.
export const asset = (path) => new URL(path, import.meta.url).href;

let renew;

// Läuft in einem Dashboard die Anmeldung bei der App ab, wird sie erneuert und die Anfrage wiederholt.
export function onExpired(login) {
  renew = login;
}

export async function api(method, path, body = {}) {
  const options = { method };
  if (method !== "GET") {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(asset(`api/${path}`), options);
    if (response.status === 401 && renew) {
      await renew();
      response = await fetch(asset(`api/${path}`), options);
    }
  } catch {
    throw new Error("Keine Verbindung zu Home Assistant");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    throw new Error(data?.error ?? `Home Assistant antwortet nicht richtig (${response.status}). Lade die Seite neu.`);
  }
  return data;
}
