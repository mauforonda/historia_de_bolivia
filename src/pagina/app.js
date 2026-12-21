// Índice: marca la sección visible y despliega sus subsecciones.
const indice = document.getElementById("indice");
const boton = document.getElementById("abrir-indice");
const enlaces = [...indice.querySelectorAll("a")];
const secciones = enlaces.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1))));
let actual;

// Desplaza solo el índice para que la sección actual quede a la vista.
function enfocaEnIndice() {
  if (!actual) return;
  const fuera = actual.offsetTop < indice.scrollTop || actual.offsetTop > indice.scrollTop + indice.clientHeight - 40;
  if (fuera) indice.scrollTop = actual.offsetTop - indice.clientHeight / 2;
}

function actualizaIndice() {
  let i = secciones.findLastIndex(s => s.getBoundingClientRect().top <= innerHeight * 0.3);
  if (scrollY + innerHeight >= document.documentElement.scrollHeight - 2) i = secciones.length - 1;
  const a = enlaces[i];
  if (a === actual) return;
  actual?.classList.remove("actual");
  actual?.removeAttribute("aria-current");
  actual = a;
  indice.querySelectorAll("li.abierto").forEach(li => li.classList.remove("abierto"));
  if (!a) return;
  a.classList.add("actual");
  a.setAttribute("aria-current", "location");
  for (let li = a.closest("li"); li; li = li.parentElement.closest("li")) li.classList.add("abierto");
  enfocaEnIndice();
}

let pendiente = false;
addEventListener("scroll", () => {
  if (pendiente) return;
  pendiente = true;
  requestAnimationFrame(() => { pendiente = false; actualizaIndice(); });
}, { passive: true });
actualizaIndice();
// La posición cambia mientras se despliegan las subsecciones.
indice.addEventListener("transitionend", e => {
  if (e.propertyName === "grid-template-rows") enfocaEnIndice();
});

function muestraIndice(ver) {
  indice.classList.toggle("visible", ver);
  boton.setAttribute("aria-expanded", ver);
}
boton.addEventListener("click", () => muestraIndice(!indice.classList.contains("visible")));
indice.addEventListener("click", e => { if (e.target.closest("a")) muestraIndice(false); });

// Tarjeta con la cita completa, desde los botones (hover, foco o toque).
const tarjeta = document.getElementById("tarjeta");
const SELECTOR = ".marca[data-ref], .footnote-ref";
const tactil = matchMedia("(hover: none)");
let ancla, espera;

function contenido(el) {
  const id = el.classList.contains("footnote-ref") ? decodeURIComponent(el.hash.slice(1)) : "ref-" + el.dataset.ref;
  const copia = document.getElementById(id).cloneNode(true);
  copia.removeAttribute("id");
  copia.className = "";
  copia.querySelector(".footnote-back")?.remove();
  // En la tarjeta el icono de la esquina se muestra con su etiqueta.
  const icono = copia.querySelector(".esquina");
  if (icono) {
    icono.className = `accion ${icono.classList.contains("libre") ? "libre" : "ficha"}`;
    icono.textContent = icono.getAttribute("aria-label") || icono.title;
  }
  const caja = document.createElement("div");
  caja.append(...copia.childNodes);
  return caja;
}

function muestra(el) {
  clearTimeout(espera);
  if (el === ancla) return;
  oculta();
  ancla = el;
  el.classList.add("activo");
  el.setAttribute("aria-describedby", "tarjeta");
  tarjeta.replaceChildren(contenido(el));
  // Se coloca sin animar y luego crece desde el botón.
  tarjeta.style.transition = "none";
  const r = el.getBoundingClientRect();
  const ancho = tarjeta.offsetWidth, alto = tarjeta.offsetHeight;
  const x = Math.max(16, Math.min(r.left, document.documentElement.clientWidth - ancho - 16));
  const abajo = r.bottom + alto + 8 <= innerHeight || r.top < alto + 8;
  tarjeta.style.left = x + scrollX + "px";
  tarjeta.style.top = (abajo ? r.bottom + 6 : r.top - alto - 6) + scrollY + "px";
  tarjeta.style.transformOrigin = `${r.left + r.width / 2 - x}px ${abajo ? "-6px" : "calc(100% + 6px)"}`;
  tarjeta.offsetWidth; // fija el estado inicial
  tarjeta.style.transition = "";
  tarjeta.classList.add("visible");
}

function oculta() {
  clearTimeout(espera);
  ancla?.classList.remove("activo");
  ancla?.removeAttribute("aria-describedby");
  ancla = null;
  tarjeta.classList.remove("visible");
}

const ocultaLuego = () => { clearTimeout(espera); espera = setTimeout(oculta, 200); };

document.addEventListener("pointerover", e => {
  if (e.pointerType === "touch") return;
  const el = e.target.closest(SELECTOR);
  if (el) { clearTimeout(espera); espera = setTimeout(() => muestra(el), 80); }
  else if (tarjeta.contains(e.target)) clearTimeout(espera);
});
document.addEventListener("pointerout", e => {
  if (e.pointerType !== "touch" && (e.target.closest(SELECTOR) || tarjeta.contains(e.target))) ocultaLuego();
});
document.addEventListener("focusin", e => { if (e.target.matches(SELECTOR)) muestra(e.target); });
document.addEventListener("click", e => {
  const el = e.target.closest(SELECTOR);
  // Con ratón, los botones con enlace abren su pestaña. En pantallas táctiles
  // no hay hover: el toque muestra la cita, que incluye el enlace.
  if (el && (tactil.matches || !el.matches(".marca.libre, .marca.ficha"))) {
    e.preventDefault();
    muestra(el);
  } else if (!el && !tarjeta.contains(e.target)) {
    oculta();
  }
});
document.addEventListener("keydown", e => { if (e.key === "Escape") { oculta(); muestraIndice(false); } });
