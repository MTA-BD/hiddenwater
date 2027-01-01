const NAMES = { 2: "Open water", 3: "Water under vegetation", 4: "Uncertain",
                5: "Hidden water", 6: "Usually water: check for plants" };
const colors = { 2: "#1e90ff", 3: "#00ffd5", 4: "#ffd000", 5: "#ff3df2", 6: "#ff7a00" };
const CODES = { latest: [2, 3, 4], frequency: [], special: [5, 6] };
let view = "latest", version = 0, map, meta, markers = [];
const $ = id => document.getElementById(id);
const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));

// Turn a code tile into a coloured picture inside the browser.
function colorize(layer, r) {
  if (layer === "frequency") {          // r is percent wet + 1
    const p = (r - 1) / 100;
    return p > 0 ? [Math.round(255 - 245 * p), Math.round(220 - 180 * p), 255, 255] : null;
  }
  return colors[r] ? [...rgb(colors[r]), 255] : null;   // dry land stays clear
}

maplibregl.addProtocol("paint", async (params) => {
  const [layer, z, x, y] = params.url.replace("paint://", "").split("?")[0].split("/");
  const res = await fetch(`data/tiles/${layer}/${z}/${x}/${y}.png`);
  const canvas = new OffscreenCanvas(256, 256);
  const ctx = canvas.getContext("2d");
  if (res.ok) {
    ctx.drawImage(await createImageBitmap(await res.blob(),
      { colorSpaceConversion: "none", premultiplyAlpha: "none" }), 0, 0);
    const img = ctx.getImageData(0, 0, 256, 256);
    const d = img.data;
    for (let i = 0; i < d.length; i += 4) {
      const c = d[i + 3] ? colorize(layer, d[i]) : null;
      d.set(c || [0, 0, 0, 0], i);
    }
    ctx.putImageData(img, 0, 0);
  }
  return { data: await createImageBitmap(canvas) };
});

const waterUrl = () => `paint://${view}/{z}/{x}/{y}?v=${version}`;
const waterSource = () => ({ type: "raster", tileSize: 256, minzoom: meta.minzoom,
  maxzoom: meta.maxzoom, tiles: [waterUrl()], bounds: meta.bbox, attribution: "NISAR data: NASA/ISRO" });
const waterLayer = () => ({ id: "water", type: "raster", source: "water",
  layout: { visibility: $("on").checked ? "visible" : "none" },
  paint: { "raster-opacity": $("opacity").value / 100, "raster-resampling": "nearest",
           "raster-fade-duration": 0 } });
// Replace the whole water layer, so no old-coloured tiles are left behind.
function repaint() {
  version++;
  map.removeLayer("water");
  map.removeSource("water");
  map.addSource("water", waterSource());
  map.addLayer(waterLayer(), "places");
  [500, 3000].forEach(t => setTimeout(() => map.triggerRepaint(), t));
}

function colorPickers() {
  $("colors").innerHTML = view === "frequency"
    ? "<p>Pale = rarely wet. Dark blue = always wet.</p>"
    : CODES[view].map(c => `<label>${NAMES[c]}<input type="color" data-c="${c}" value="${colors[c]}"></label>`).join("");
  $("colors").querySelectorAll("input").forEach(el =>
    el.onchange = () => { colors[el.dataset.c] = el.value; repaint(); });
}

// Read the code stored under a tapped point.
async function codeAt(layer, lngLat) {
  const z = meta.maxzoom, k = 2 ** z, lat = lngLat.lat * Math.PI / 180;
  const fx = (lngLat.lng + 180) / 360 * k;
  const fy = (1 - Math.asinh(Math.tan(lat)) / Math.PI) / 2 * k;
  const res = await fetch(`data/tiles/${layer}/${z}/${Math.floor(fx)}/${Math.floor(fy)}.png`);
  if (!res.ok) return 0;
  const ctx = new OffscreenCanvas(256, 256).getContext("2d");
  ctx.drawImage(await createImageBitmap(await res.blob(),
    { colorSpaceConversion: "none", premultiplyAlpha: "none" }), 0, 0);
  const px = ctx.getImageData(Math.floor((fx % 1) * 256), Math.floor((fy % 1) * 256), 1, 1).data;
  return px[3] ? px[0] : 0;
}

// Search runs only when you press Go (the free OpenStreetMap service forbids search-as-you-type).
let pin;
async function findPlace(ev) {
  ev.preventDefault();
  const q = $("place").value.trim();
  if (!q) return;
  $("found").textContent = "Searching…";
  try {
    const res = await fetch("https://nominatim.openstreetmap.org/search?format=json&limit=1&q=" + encodeURIComponent(q));
    const [hit] = await res.json();
    if (!hit) { $("found").textContent = "Not found. Try another spelling."; return; }
    $("found").textContent = hit.display_name + " (search © OpenStreetMap)";
    if (pin) pin.remove();
    pin = new maplibregl.Marker().setLngLat([+hit.lon, +hit.lat]).addTo(map);
    map.flyTo({ center: [+hit.lon, +hit.lat], zoom: 11 });
  } catch {
    $("found").textContent = "Search failed. Check your internet.";
  }
}

async function start() {
  meta = await (await fetch("data/meta.json")).json();
  const patches = await (await fetch("data/patches.geojson")).json();
  const [w, s, e, n] = meta.bbox;
  const day = new Date(Date.now() - 2 * 864e5).toISOString().slice(0, 10);
  [...$("view").options].forEach(o => o.disabled = !meta.layers.includes(o.value));
  map = new maplibregl.Map({
    container: "map", bounds: [[w, s], [e, n]], fitBoundsOptions: { padding: 60 },
    style: { version: 8, sources: {
      s2: { type: "raster", tileSize: 256, maxzoom: 14,
        tiles: ["https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg"],
        attribution: "Sentinel-2 cloudless - https://s2maps.eu by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016)" },
      places: { type: "raster", tileSize: 256, maxzoom: 14,
        tiles: ["https://tiles.maps.eox.at/wmts/1.0.0/overlay_bright_3857/default/g/{z}/{y}/{x}.png"],
        attribution: "Borders and names: data © OpenStreetMap contributors, rendering © EOX" },
      daily: { type: "raster", tileSize: 256, maxzoom: 9,
        tiles: [`https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/VIIRS_SNPP_CorrectedReflectance_TrueColor/default/${day}/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg`],
        attribution: "NASA GIBS" }
    }, layers: [
      { id: "s2", type: "raster", source: "s2" },
      { id: "daily", type: "raster", source: "daily", layout: { visibility: "none" } },
      { id: "places", type: "raster", source: "places" }
    ] }
  });
  map.on("load", () => { map.addSource("water", waterSource()); map.addLayer(waterLayer(), "places"); });
  map.addControl(new maplibregl.NavigationControl(), "top-right");
  map.addControl(new maplibregl.ScaleControl());
  map.addControl(new maplibregl.GeolocateControl({ trackUserLocation: false }), "top-right");
  $("names").onchange = e => map.setLayoutProperty("places", "visibility", e.target.checked ? "visible" : "none");
  $("search").onsubmit = findPlace;
  markers = patches.features.map(f => {
    const ring = f.geometry.coordinates[0];
    const b = ring.reduce((b, p) => b.extend(p), new maplibregl.LngLatBounds(ring[0], ring[0]));
    const el = document.createElement("div");
    el.className = "date";
    el.textContent = f.properties.date;
    // bottom edge of the patch, as a label "below" it
    return new maplibregl.Marker({ element: el, anchor: "bottom" })
      .setLngLat([b.getCenter().lng, b.getSouth()]).addTo(map);
  });
  $("on").onchange = e => map.setLayoutProperty("water", "visibility", e.target.checked ? "visible" : "none");
  $("opacity").oninput = e => map.setPaintProperty("water", "raster-opacity", e.target.value / 100);
  $("view").onchange = e => { view = e.target.value; colorPickers(); repaint(); };
  $("base").onchange = e => ["s2", "daily"].forEach(id =>
    map.setLayoutProperty(id, "visibility", id === e.target.value ? "visible" : "none"));
  $("labels").onchange = e => markers.forEach(m => m.getElement().style.display = e.target.checked ? "" : "none");
  map.on("click", async ev => {
    const code = await codeAt("latest", ev.lngLat);
    const f = meta.layers.includes("frequency") ? await codeAt("frequency", ev.lngLat) : 0;
    const what = code === 1 ? "Dry land" : NAMES[code] || "No radar data here";
    const often = f ? `<br>Wet in ${f - 1}% of passes` : "";
    new maplibregl.Popup().setLngLat(ev.lngLat)
      .setHTML(`<b>${what}</b>${often}<br>${ev.lngLat.lat.toFixed(4)}, ${ev.lngLat.lng.toFixed(4)}`).addTo(map);
  });
  if (innerWidth < 600) $("panel").open = false;
  colorPickers();
  $("info").textContent = `${meta.name}. Passes: ${meta.passes.map(t => t.slice(0, 10)).join(", ")}. Estimates only, not for navigation or safety decisions.`;
}
start().catch(err => { $("info").textContent = "Could not load the map data: " + err.message; });
