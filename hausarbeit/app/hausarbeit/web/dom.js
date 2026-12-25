// Baut Elemente. Text landet immer als Text im Dokument, nie als HTML.
export function h(tag, props = {}, ...children) {
  const element = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) element.addEventListener(key.slice(2), value);
    else if (key in element && key !== "list") element[key] = value;
    else element.setAttribute(key, value);
  }
  element.append(...children.flat(Infinity).filter((child) => child !== null && child !== undefined && child !== false));
  return element;
}

const toast = document.querySelector("#toast");
let toastTimer;

export function showToast(text, action) {
  clearTimeout(toastTimer);
  toast.replaceChildren(h("span", {}, text));
  if (action) {
    toast.prepend(...(action.pictures ?? []));
    toast.append(h("button", { type: "button", onclick: () => { hideToast(); action.run(); } }, action.label));
  }
  toast.hidden = false;
  toastTimer = setTimeout(hideToast, action ? 8000 : 5000);
}

function hideToast() {
  toast.hidden = true;
}
