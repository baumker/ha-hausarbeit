// Belohnung beim Abhaken: Pixel-Feuerwerk und eine Vibration, die mit jedem Knall mitgeht.
const PIXEL = 4;
const GRAVITY = 90;
const FLIGHT = 260;
const COLORS = ["#6fb53f", "#f2a900", "#e8563a", "#2f8fdc", "#a95fd6", "#ff7fb0"];

// Wann die Raketen platzen, in Millisekunden nach dem Abhaken.
const BANGS = [320, 540];

const canvas = document.createElement("canvas");
canvas.id = "fireworks";
canvas.ariaHidden = "true";
const context = canvas.getContext("2d");
const calm = matchMedia("(prefers-reduced-motion: reduce)");

let particles = [];
let rockets = [];
let running = false;
let before;

const between = (low, high) => low + Math.random() * (high - low);
const pick = () => COLORS[Math.floor(Math.random() * COLORS.length)];

export const tick = () => navigator.vibrate?.(20);

function vibrate(bangs) {
  const pattern = [40];
  let end = 40;
  for (const bang of bangs) {
    pattern.push(bang - end, 55);
    end = bang + 55;
  }
  navigator.vibrate?.(pattern);
}

function burst(x, y, count, speed, colors) {
  for (let index = 0; index < count; index++) {
    const angle = ((index + Math.random() * 0.6) / count) * 2 * Math.PI;
    const force = speed * between(0.45, 1);
    particles.push({
      x, y, vx: Math.cos(angle) * force, vy: Math.sin(angle) * force,
      age: 0, life: between(0.5, 0.95), size: Math.random() < 0.65 ? 2 : 1, color: colors[index % colors.length],
    });
  }
}

function frame(now) {
  const step = Math.min(0.05, (now - before) / 1000);
  before = now;
  context.clearRect(0, 0, canvas.width, canvas.height);
  rockets = rockets.filter((rocket) => {
    const share = (now - rocket.start) / FLIGHT;
    if (share >= 1) {
      burst(rocket.toX, rocket.toY, 34, 70, [rocket.color, rocket.color, pick()]);
      return false;
    }
    if (share > 0) {
      const eased = 1 - (1 - share) ** 2;
      context.fillStyle = rocket.color;
      context.fillRect(Math.round(rocket.x + (rocket.toX - rocket.x) * eased), Math.round(rocket.y + (rocket.toY - rocket.y) * eased), 2, 3);
    }
    return true;
  });
  particles = particles.filter((particle) => {
    particle.age += step;
    if (particle.age >= particle.life) return false;
    const drag = Math.exp(-2.2 * step);
    particle.vx *= drag;
    particle.vy = particle.vy * drag + GRAVITY * step;
    particle.x += particle.vx * step;
    particle.y += particle.vy * step;
    const left = 1 - particle.age / particle.life;
    // Statt auszublenden funkeln die Pixel zum Schluss.
    if (left < 0.3 && Math.random() < 0.4) return true;
    const size = left > 0.35 ? particle.size : 1;
    context.fillStyle = particle.color;
    context.fillRect(Math.round(particle.x), Math.round(particle.y), size, size);
    return true;
  });
  running = particles.length > 0 || rockets.length > 0;
  if (running) requestAnimationFrame(frame);
  else canvas.remove();
}

export function celebrate(element) {
  // Wer Animationen abgeschaltet hat, spürt nur eine kurze Vibration.
  vibrate(calm.matches ? [] : BANGS);
  if (calm.matches) return;
  const box = element?.isConnected ? element.getBoundingClientRect() : { left: innerWidth / 2, top: innerHeight / 2, width: 0, height: 0 };
  const x = (box.left + box.width / 2) / PIXEL;
  const y = (box.top + box.height / 2) / PIXEL;
  const now = performance.now();
  if (!running) {
    canvas.width = Math.ceil(innerWidth / PIXEL);
    canvas.height = Math.ceil(innerHeight / PIXEL);
    document.body.append(canvas);
  }
  burst(x, y, 18, 70, COLORS);
  // Die Raketen steigen vom Haken schräg nach links auf, damit rechts nichts aus dem Bild fliegt.
  BANGS.forEach((bang, index) => {
    const reach = Math.min(canvas.width * 0.75, 90);
    rockets.push({
      x, y, color: COLORS[(index * 2 + 2) % COLORS.length], start: now + bang - FLIGHT,
      toX: Math.max(20, x - reach * (((index * 0.37 + 0.28) % 0.85) + between(-0.05, 0.05))),
      toY: Math.max(18, y - between(25, 50)),
    });
  });
  if (running) return;
  running = true;
  before = now;
  requestAnimationFrame(frame);
}
