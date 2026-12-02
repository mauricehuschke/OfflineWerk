"use strict";
(() => {
  const el = (id) => document.getElementById(id);
  const canvas = el("map"), ctx = canvas.getContext("2d");
  let token = "";
  try { token = sessionStorage.getItem("offlinewerk.token") || ""; } catch (_) { /* Show the local sign-in hint below. */ }
  const cache = new Map(), active = new Map();
  let queue = [], visible = new Set(), generation = 0;
  let source = null, meta = null, zoom = 0, center = {x: 0.5, y: 0.5};
  let width = 1, height = 1, frame = null, drag = null;
  const clamp = (n, low, high) => Math.max(low, Math.min(high, n));
  function project(lon, lat) {
    const r = clamp(lat, -85.05112878, 85.05112878) * Math.PI / 180;
    return {x: (lon + 180) / 360, y: (1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2};
  }
  function message(title, body) {
    el("empty-title").textContent = title;
    el("empty-message").textContent = body;
    el("empty").hidden = false;
  }
  async function request(path) {
    const response = await fetch(path, {headers: {"X-Offlinewerk-Token": token}, cache: "no-store"});
    if (!response.ok) {
      let payload = {};
      try { payload = await response.json(); } catch (_) { /* Non-JSON connection failure. */ }
      throw new Error(payload.error || "Die Datenplatte oder der lokale Server ist nicht erreichbar.");
    }
    return response.json();
  }
  function resetTiles() {
    generation += 1;
    for (const controller of active.values()) controller.abort();
    active.clear();
    queue = [];
    visible.clear();
    for (const value of cache.values()) if (value.image) value.image.close();
    cache.clear();
  }
  function schedule() {
    if (frame === null) frame = requestAnimationFrame(() => { frame = null; draw(); });
  }
  function fit() {
    if (!meta) return;
    const [west, south, east, north] = meta.bounds;
    const a = project(west, north), b = project(east, south);
    center = {x: (a.x + b.x) / 2, y: (a.y + b.y) / 2};
    const extent = Math.max((b.x - a.x) / Math.max(100, width - 80), (b.y - a.y) / Math.max(100, height - 80), 1e-9);
    zoom = clamp(Math.floor(Math.log2(1 / (256 * extent))), meta.minzoom, meta.maxzoom);
    schedule();
  }
  function setZoom(delta, px = width / 2, py = height / 2) {
    if (!meta) return;
    const next = clamp(zoom + delta, meta.minzoom, meta.maxzoom);
    const oldScale = 256 * 2 ** zoom, nextScale = 256 * 2 ** next;
    center.x += (px - width / 2) * (1 / oldScale - 1 / nextScale);
    center.y = clamp(center.y + (py - height / 2) * (1 / oldScale - 1 / nextScale), 0, 1);
    center.x = ((center.x % 1) + 1) % 1;
    zoom = next;
    schedule();
  }
  function draw() {
    ctx.fillStyle = "#e6ebe2";
    ctx.fillRect(0, 0, width, height);
    if (!meta) return;
    const count = 2 ** zoom, scale = 256 * count;
    const left = center.x * scale - width / 2, top = center.y * scale - height / 2;
    const nextVisible = new Set(), requested = [];
    let present = 0, absent = 0;
    for (let ty = Math.floor(top / 256); ty <= Math.floor((top + height) / 256); ty += 1) {
      if (ty < 0 || ty >= count) continue;
      for (let tx = Math.floor(left / 256); tx <= Math.floor((left + width) / 256); tx += 1) {
        const x = ((tx % count) + count) % count;
        const key = `${source}/${zoom}/${x}/${ty}`;
        nextVisible.add(key);
        const tile = cache.get(key), dx = tx * 256 - left, dy = ty * 256 - top;
        if (tile && tile.image) {
          ctx.drawImage(tile.image, dx, dy, 256, 256);
          present += 1;
        } else {
          ctx.strokeStyle = "#ccd7cc"; ctx.strokeRect(dx, dy, 256, 256);
          if (tile) absent += 1;
          else if (!active.has(key)) requested.push({key, source, z: zoom, x, y: ty});
        }
      }
    }
    visible = nextVisible;
    queue = requested;
    for (const [key, controller] of active) if (!visible.has(key)) controller.abort();
    while (cache.size > 128) {
      const candidate = [...cache.keys()].find((key) => !visible.has(key));
      if (candidate === undefined) break;
      if (cache.get(candidate).image) cache.get(candidate).image.close();
      cache.delete(candidate);
    }
    const lon = center.x * 360 - 180;
    const lat = Math.atan(Math.sinh(Math.PI * (1 - 2 * center.y))) * 180 / Math.PI;
    el("position").textContent = `${lat.toFixed(5)}°, ${lon.toFixed(5)}° · Zoom ${zoom}`;
    el("status").textContent = `${present} sichtbare Kacheln geladen${absent ? ` · ${absent} Kacheln fehlen oder sind nicht lesbar` : ""}. Nur gespeicherte Abdeckung verfügbar.`;
    el("zoom-in").disabled = zoom >= meta.maxzoom;
    el("zoom-out").disabled = zoom <= meta.minzoom;
    pump();
  }
  function pump() {
    while (active.size < 6 && queue.length) {
      const job = queue.shift();
      if (cache.has(job.key) || active.has(job.key) || !visible.has(job.key)) continue;
      const controller = new AbortController(), currentGeneration = generation;
      active.set(job.key, controller);
      (async () => {
        try {
          const response = await fetch(`/api/maps/${encodeURIComponent(job.source)}/tiles/${job.z}/${job.x}/${job.y}`,
            {headers: {"X-Offlinewerk-Token": token}, signal: controller.signal, cache: "no-store"});
          if (currentGeneration !== generation) return;
          if (response.status === 403) throw new Error("Bitte die Oberfläche über den OfflineWerk-Startmenüeintrag neu öffnen.");
          if (!response.ok) { cache.set(job.key, {missing: true}); return; }
          const bitmap = await createImageBitmap(await response.blob());
          if (currentGeneration !== generation || controller.signal.aborted) { bitmap.close(); return; }
          cache.set(job.key, {image: bitmap});
        } catch (error) {
          if (error.name !== "AbortError" && currentGeneration === generation) {
            cache.set(job.key, {missing: true});
            el("status").textContent = error.message;
          }
        } finally {
          if (active.get(job.key) === controller) active.delete(job.key);
          if (currentGeneration === generation) schedule();
        }
      })();
    }
  }
  async function selectMap(id) {
    resetTiles();
    source = id; meta = null;
    try {
      const value = await request(`/api/maps/${encodeURIComponent(id)}/meta`);
      if (source !== id) return;
      meta = value;
      el("empty").hidden = true;
      el("attribution").textContent = value.attribution;
      el("fit").disabled = false;
      fit();
    } catch (error) {
      message("Karte nicht verfügbar", error.message);
    }
  }
  async function load() {
    resetTiles(); meta = null; source = null;
    el("fit").disabled = true;
    el("zoom-in").disabled = true; el("zoom-out").disabled = true;
    el("map-source").disabled = true;
    el("attribution").textContent = "";
    schedule();
    if (!token) {
      message("Oberfläche erneut öffnen", "Starte OfflineWerk über den Startmenüeintrag, damit diese lokale Sitzung angemeldet ist.");
      return;
    }
    try {
      const result = await request("/api/maps");
      el("map-source").replaceChildren();
      if (!result.maps.length) {
        const option = new Option("Noch kein Kartenmaterial", "");
        el("map-source").append(option);
        message("Deine Karte fehlt noch", "Importiere Raster-MBTiles mit dem Befehl offlinewerk import-map oder richte eine geprüfte HTTPS-Quelle ein. Vektorkarten, Routenberechnung und Adresssuche gehören noch nicht zu diesem Betrachter.");
        return;
      }
      for (const entry of result.maps) el("map-source").append(new Option(entry.title, entry.id));
      el("map-source").disabled = false;
      await selectMap(result.maps[0].id);
    } catch (error) {
      message("Datenplatte nicht verfügbar", error.message);
    }
  }
  new ResizeObserver(() => {
    const box = canvas.getBoundingClientRect(), ratio = Math.min(window.devicePixelRatio || 1, 2);
    width = box.width; height = box.height;
    canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    schedule();
  }).observe(canvas);
  canvas.addEventListener("pointerdown", (event) => {
    if (!meta) return;
    drag = {x: event.clientX, y: event.clientY, cx: center.x, cy: center.y};
    canvas.setPointerCapture(event.pointerId); canvas.classList.add("dragging");
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!drag) return;
    const scale = 256 * 2 ** zoom;
    center = {x: ((drag.cx - (event.clientX - drag.x) / scale) % 1 + 1) % 1,
              y: clamp(drag.cy - (event.clientY - drag.y) / scale, 0, 1)};
    schedule();
  });
  for (const name of ["pointerup", "pointercancel", "lostpointercapture"]) canvas.addEventListener(name, () => { drag = null; canvas.classList.remove("dragging"); });
  canvas.addEventListener("wheel", (event) => {
    event.preventDefault();
    const box = canvas.getBoundingClientRect();
    setZoom(event.deltaY < 0 ? 1 : -1, event.clientX - box.left, event.clientY - box.top);
  }, {passive: false});
  canvas.addEventListener("keydown", (event) => {
    if (!meta) return;
    const shift = 100 / (256 * 2 ** zoom);
    if (event.key === "ArrowLeft") center.x -= shift;
    else if (event.key === "ArrowRight") center.x += shift;
    else if (event.key === "ArrowUp") center.y -= shift;
    else if (event.key === "ArrowDown") center.y += shift;
    else if (["+", "="].includes(event.key)) setZoom(1);
    else if (event.key === "-") setZoom(-1);
    else return;
    event.preventDefault(); center.x = (center.x % 1 + 1) % 1; center.y = clamp(center.y, 0, 1); schedule();
  });
  el("zoom-in").addEventListener("click", () => setZoom(1));
  el("zoom-out").addEventListener("click", () => setZoom(-1));
  el("fit").addEventListener("click", fit);
  el("reload").addEventListener("click", load);
  el("map-source").addEventListener("change", (event) => selectMap(event.target.value));
  load();
})();
