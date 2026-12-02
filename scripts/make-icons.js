// Renders the launcher icon and splash source images (assets/*.png), then run:  npx capacitor-assets generate --android
const { chromium } = require("playwright");
const path = require("path");

const NAVY = "#17364b", TEAL = "#3c8190";
const pin = (scale, tx, ty) => `
  <g transform="translate(${tx} ${ty}) scale(${scale}) translate(-512 -525)">
    <path d="M512 810 C512 810 322 610 322 430 A190 190 0 1 1 702 430 C702 610 512 810 512 810 Z" fill="#fff"/>
    <circle cx="512" cy="430" r="122" fill="${TEAL}"/>
    <rect x="490" y="352" width="44" height="104" rx="22" fill="#fff"/>
    <circle cx="512" cy="506" r="26" fill="#fff"/>
  </g>`;
const svg = (size, body, bg) => `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">${bg ? `<rect width="${size}" height="${size}" fill="${bg}"/>` : ""}${body}</svg>`;

const jobs = [
  ["icon-only.png", svg(1024, pin(1, 512, 525), NAVY), 1024],
  ["icon-foreground.png", svg(1024, pin(1, 512, 525), null), 1024],
  ["icon-background.png", svg(1024, "", NAVY), 1024],
  ["splash.png", svg(2732, pin(0.9, 1366, 1366), NAVY), 2732],
  ["splash-dark.png", svg(2732, pin(0.9, 1366, 1366), NAVY), 2732],
];

(async () => {
  const browser = await chromium.launch();
  for (const [name, markup, size] of jobs) {
    const page = await browser.newPage({ viewport: { width: size, height: size } });
    await page.setContent(`<html><body style="margin:0;background:transparent">${markup}</body></html>`);
    await page.screenshot({ path: path.join(__dirname, "..", "assets", name), omitBackground: true });
    await page.close();
  }
  await browser.close();
  console.log("wrote", jobs.map((j) => j[0]).join(", "));
})();
