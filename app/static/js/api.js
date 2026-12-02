// Cliente HTTP común. Las pantallas solo hablan con la API; nunca con la base de datos.
const API = (() => {
  const CLAVE = "carsystem_sesion";

  function sesion() {
    try { return JSON.parse(sessionStorage.getItem(CLAVE) || "null"); } catch { return null; }
  }
  function guardarSesion(datos) { sessionStorage.setItem(CLAVE, JSON.stringify(datos)); }
  function cerrarSesion() { sessionStorage.removeItem(CLAVE); location.href = "/login"; }

  async function pedir(metodo, ruta, cuerpo, { auth = false } = {}) {
    const cabeceras = { "Accept": "application/json" };
    if (cuerpo !== undefined) cabeceras["Content-Type"] = "application/json";
    if (auth) {
      const s = sesion();
      if (!s) { location.href = "/login"; throw new Error("Sin sesión"); }
      cabeceras["Authorization"] = "Bearer " + s.token;
    }
    const r = await fetch(ruta, { method: metodo, headers: cabeceras, body: cuerpo !== undefined ? JSON.stringify(cuerpo) : undefined });
    let datos = null;
    try { datos = await r.json(); } catch { /* sin cuerpo */ }
    if (r.status === 401 && auth) { cerrarSesion(); throw new Error("Sesión expirada"); }
    if (!r.ok) {
      let msg = (datos && datos.detail) || `Error ${r.status}`;
      if (datos && Array.isArray(datos.errores)) msg += " " + datos.errores.map(e => `${e.campo}: ${e.mensaje}`).join("; ");
      const err = new Error(msg); err.status = r.status; throw err;
    }
    return datos;
  }

  return {
    sesion, guardarSesion, cerrarSesion,
    get: (ruta, opc) => pedir("GET", ruta, undefined, opc),
    post: (ruta, cuerpo, opc) => pedir("POST", ruta, cuerpo, opc),
    put: (ruta, cuerpo, opc) => pedir("PUT", ruta, cuerpo, opc),
    patch: (ruta, cuerpo, opc) => pedir("PATCH", ruta, cuerpo, opc),
  };
})();

// Utilidades de presentación (todo el texto se inserta con textContent para evitar XSS).
const U = {
  cop(v) { return v == null ? "—" : "$" + Math.round(v).toLocaleString("es-CO"); },
  num(v, d = 1) { return v == null ? "—" : Number(v).toLocaleString("es-CO", { maximumFractionDigits: d }); },
  duracion(seg) {
    if (seg == null) return "—";
    if (seg < 1) return Math.max(1, Math.round(seg * 1000)) + " ms";
    if (seg < 60) return U.num(seg, 2) + " s";
    if (seg < 3600) return U.num(seg / 60, 1) + " min";
    return U.num(seg / 3600, 2) + " h";
  },
  el(etiqueta, props = {}, ...hijos) {
    const n = document.createElement(etiqueta);
    for (const [k, v] of Object.entries(props)) {
      if (v == null || v === false) continue;
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? "" : v);
    }
    for (const h of hijos.flat()) {
      if (h == null || h === false) continue;
      n.append(h instanceof Node ? h : document.createTextNode(String(h)));
    }
    return n;
  },
  vaciar(n) { while (n.firstChild) n.removeChild(n.firstChild); return n; },
  aviso(contenedor, tipo, texto) {
    U.vaciar(contenedor).append(U.el("div", { class: `aviso ${tipo}`, text: texto }));
  },
  insigniaStock(estado) {
    const c = estado === "Disponible" ? "ins-ok" : estado === "Pocas unidades" ? "ins-alerta" : "ins-mal";
    return U.el("span", { class: `insignia ${c}`, text: estado });
  },
};
