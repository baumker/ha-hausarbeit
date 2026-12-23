// Pfade bleiben relativ, weil Home Assistant die App unter einer wechselnden Adresse einbindet.
export async function api(method, path, body = {}) {
  const options = { method };
  if (method !== "GET") {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(`api/${path}`, options);
  } catch {
    throw new Error("Keine Verbindung zu Home Assistant");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    throw new Error(data?.error ?? `Home Assistant antwortet nicht richtig (${response.status}). Lade die Seite neu.`);
  }
  return data;
}
