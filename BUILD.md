# PNW RoadWatch: Android app

A Capacitor wrapper around your existing web app. The web code lives in `www/`;
`android/` is the native Android project that displays it.

## Option A: build the APK online (no installs)
1. Create a new GitHub repo (private is fine) and upload everything in this folder
   (including the hidden `.github` folder).
2. On GitHub: **Actions → Build Android APK → Run workflow**.
3. When it finishes (about 5 minutes), open the run and download the **PNW-RoadWatch-debug-apk** artifact. Unzip it to get `app-debug.apk`.
4. Send `app-debug.apk` to your phone, open it, and allow "install unknown apps" when asked.

## Option B: build locally with Android Studio
1. Install Node 22+ and Android Studio.
2. In this folder: `npm install` then `npm run sync`
3. `npx cap open android`, then **Build → Build APK(s)**, or press Run with a phone/emulator connected.

## Changing the web app later
Edit files in `www/`, then run `npm run sync` (or just push to GitHub and re-run the workflow).
`npm run sync` also refreshes the bundled Leaflet/Turf copies in `www/vendor`.

## Things worth knowing
* **Backend:** the app calls your existing Render backend
  (`https://cpts322-pnw-roadwatch-866b.onrender.com/api/alerts`). If that service is on a free
  tier it sleeps when idle, so the first load after a while can take up to a minute.
  The app keeps the last alerts it received and shows them (with a banner) if the backend is slow or you're offline.
* **Why the app uses `diogee23.github.io` as its internal address** (`capacitor.config.json`): your backend only accepts
  requests from `https://diogee23.github.io`, and your Google Maps key is probably restricted to that site.
  Presenting the app under that same address means both keep working with no changes. If search or routes show a Google
  "referer not allowed" error, add `https://diogee23.github.io/*` to the key's allowed referrers in Google Cloud Console.
* The Google Maps key is in `www/index.html` (as in your original). Keep it restricted to the three APIs you use
  (Maps JavaScript, Places, Routes).
* This produces a **debug** APK for personal use. It is not signed for the Play Store.
