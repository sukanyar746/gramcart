/* Map helpers shared by the customer app and the staff portal.
   Leaflet is vendored in /vendor/leaflet (no key, no build). Map tiles come from OpenStreetMap, routes from the public OSRM demo server.
   Both are free services without an API key; for heavy use switch to a paid provider (see README, "Maps and billing"). */
const PKMap = (() => {
  const TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
  const available = () => typeof L !== "undefined";
  function create(el, center, zoom) {
    if (!available()) { el.innerHTML = '<div class="empty">The map library did not load.</div>'; return null; }
    const map = L.map(el, { zoomControl: true }).setView(center || [12.97, 77.59], zoom || 13);
    L.tileLayer(TILES, { maxZoom: 19, attribution: "© OpenStreetMap contributors" }).addTo(map);
    setTimeout(() => map.invalidateSize(), 200);
    return map;
  }
  const pin = (map, lat, lng, label, color) => {
    const m = L.circleMarker([lat, lng], { radius: 9, color: "#fff", weight: 2, fillColor: color || "#00BF6D", fillOpacity: 1 }).addTo(map);
    if (label) m.bindTooltip(label, { permanent: false });
    return m;
  };
  /* Route by road. If OSRM cannot be reached we draw a straight line and say so (no made-up numbers). */
  async function route(a, b) {
    try {
      const u = `https://router.project-osrm.org/route/v1/driving/${a[1]},${a[0]};${b[1]},${b[0]}?overview=full&geometries=geojson`;
      const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 6000);
      const r = await fetch(u, { signal: ctl.signal }); clearTimeout(t);
      const j = await r.json();
      if (j.code !== "Ok" || !j.routes.length) throw new Error("no route");
      const rt = j.routes[0];
      return { coords: rt.geometry.coordinates.map(([x, y]) => [y, x]), minutes: Math.max(1, Math.round(rt.duration / 60)), km: rt.distance / 1000, road: true };
    } catch (e) {
      const km = haversine(a, b);
      return { coords: [a, b], minutes: Math.max(1, Math.round(km / 20 * 60)), km, road: false };
    }
  }
  function haversine(a, b) {
    const p = Math.PI / 180, x = Math.sin((b[0] - a[0]) * p / 2) ** 2 + Math.cos(a[0] * p) * Math.cos(b[0] * p) * Math.sin((b[1] - a[1]) * p / 2) ** 2;
    return 12742 * Math.asin(Math.sqrt(x));
  }
  /* Human text for every way location can fail. */
  function geoError(e) {
    if (!navigator.geolocation) return "This browser cannot share location.";
    if (e && e.code === 1) return "Location permission was denied. Allow it in the browser settings, or type the address instead.";
    if (e && e.code === 2) return "Your position could not be found (GPS signal missing).";
    if (e && e.code === 3) return "Finding your position took too long. Try again outdoors.";
    return "Location is not available.";
  }
  function here() {
    return new Promise((ok, no) => {
      if (!navigator.geolocation) return no(new Error(geoError()));
      navigator.geolocation.getCurrentPosition((p) => ok([p.coords.latitude, p.coords.longitude, p.coords.accuracy]), (e) => no(new Error(geoError(e))),
        { enableHighAccuracy: true, timeout: 15000, maximumAge: 10000 });
    });
  }
  function watch(onPos, onErr) {
    if (!navigator.geolocation) { onErr(new Error(geoError())); return () => {}; }
    const id = navigator.geolocation.watchPosition((p) => onPos([p.coords.latitude, p.coords.longitude, p.coords.accuracy]), (e) => onErr(new Error(geoError(e))),
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 20000 });
    return () => navigator.geolocation.clearWatch(id);
  }
  const navLink = (lat, lng) => `https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=%3B${lat}%2C${lng}`;
  const gmapsLink = (lat, lng) => `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}&travelmode=driving`;
  return { create, pin, route, haversine, here, watch, geoError, navLink, gmapsLink, available };
})();
