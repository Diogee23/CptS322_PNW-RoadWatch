// Copies Leaflet and Turf from node_modules into www/vendor so the app doesn't rely on a CDN.
const fs = require("fs");
const path = require("path");
const root = path.join(__dirname, "..");
const nm = (...p) => path.join(root, "node_modules", ...p);
const out = (...p) => path.join(root, "www", "vendor", ...p);

fs.mkdirSync(out("leaflet", "images"), { recursive: true });
fs.copyFileSync(nm("leaflet", "dist", "leaflet.js"), out("leaflet", "leaflet.js"));
fs.copyFileSync(nm("leaflet", "dist", "leaflet.css"), out("leaflet", "leaflet.css"));
for (const f of fs.readdirSync(nm("leaflet", "dist", "images"))) {
  fs.copyFileSync(nm("leaflet", "dist", "images", f), out("leaflet", "images", f));
}
fs.mkdirSync(out("turf"), { recursive: true });
fs.copyFileSync(nm("@turf", "turf", "turf.min.js"), out("turf", "turf.min.js"));
console.log("Vendored Leaflet 1.9.4 and Turf 6.5.0 into www/vendor");
