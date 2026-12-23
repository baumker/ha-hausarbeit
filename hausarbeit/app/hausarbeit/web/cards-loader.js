// hausarbeit-karten: lädt die Karten aus der App. Diese Zeilen stehen als Ressource in Home Assistant.
const app = "APP_SLUG";
const ask = async (what) =>
  (await window.hassConnection).conn.sendMessagePromise({ type: `supervisor/ingress/${what}`, slug: app });
const login = async () => {
  const { session } = await ask("session");
  const secure = location.protocol === "https:" ? ";Secure" : "";
  document.cookie = `ingress_session=${session};path=/api/hassio_ingress/;SameSite=Strict${secure}`;
};
const load = async () => {
  try {
    const { ingress_url } = await ask("info");
    await login();
    const cards = await import(new URL(`${ingress_url}cards.js`, location.origin));
    await cards.define(app, login);
  } catch (error) {
    console.warn("Hausarbeit-Karten: neuer Versuch in 10 Sekunden", error);
    setTimeout(load, 10000);
  }
};
load();
