# SnapDoc Scanner: your own installable app

This folder is the complete SnapDoc app. It belongs to you: no Claude account is
needed to run it, and once it's installed it opens even without internet.

## 1. Put it online (one time, about 5 minutes)

An iPhone can only install a web app from an `https://` address, so the folder
needs a free host first. Pick one:

**Vercel (you already use it)**
1. On your PC, unzip this folder and open a terminal inside it.
2. Run `npx vercel --prod` and accept the defaults.
3. Vercel prints your address, for example `https://snapdoc-app.vercel.app`.

**GitHub Pages**
1. Create a new repository on github.com, for example `snapdoc`.
2. Click **Add file → Upload files** and drag in everything inside this folder
   (index.html, sw.js, the icons, fonts and vendor folders, etc.).
3. Go to **Settings → Pages**, choose **Deploy from a branch**, branch `main`,
   folder `/ (root)`, and save. Your address is `https://YOUR-NAME.github.io/snapdoc/`.

## 2. Install it

**iPhone:** open your address in **Safari** → tap **Share** → **Add to Home Screen** → **Add**.
**PC (Chrome or Edge):** open your address → click the install icon in the address bar
(or menu → **Install SnapDoc**).
**Android (Chrome):** open your address → menu → **Install app**.

## 3. Turn on the AI tools (optional)

Text recognition, translation, summaries, tables to Excel, homework help and the
object counter use Claude through your own API key:

1. Get a key at console.anthropic.com (API keys). Usage is billed to that account.
2. In SnapDoc, tap the **cloud icon** on the home screen → paste the key → **Save**.

The key is stored only on that device. Everything else (scanning, filters, markup,
signatures, stamps, PDF/Word/PowerPoint/JPG export, QR codes, ID photos, cards,
folders, PIN lock) works without a key and without internet.

## 4. Move your scans from the Claude version

1. Open SnapDoc inside Claude → cloud icon → **Back up all scans**. Save the file.
2. Open your installed app → cloud icon → **Restore a backup** → pick that file.

Make a fresh backup now and then. Scans live on each device, so a backup is
your safety copy if a phone is lost or reset.

## Updating later

Replace the files on your host with a newer version of this folder. The installed
app picks up the update the next time it opens with internet.

## Try it on your PC first (optional)

Inside this folder run `python -m http.server 8000`, then open
`http://localhost:8000` in Chrome.

## What's in the folder

- `index.html`: the app
- `standalone.js`: connects AI, saving files and read-aloud when running outside Claude
- `sw.js`: keeps the app on your device so it opens offline
- `manifest.webmanifest` and `icons/`: name and icon for your home screen
- `vendor/` and `fonts/`: PDF, Word, Excel, PowerPoint and QR tools, and fonts, stored locally
