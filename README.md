# Booklix

A local, VPN-only web app for browsing and downloading EPUBs from Z-Library, with a streaming-style home page, AI recommendations and one-click sending to a Kobo e-reader.

The server runs on your Mac (`127.0.0.1`) and refuses to make any network request unless your traffic goes through a VPN tunnel. The interface is in Portuguese (Portugal).

> **Disclaimer.** This is an unofficial, personal project and is not affiliated with Z-Library, Kobo/Rakuten or Google. Downloading copyrighted books without permission is illegal in many countries (including the EU). Use it only for public-domain works, open-access titles or books you have the right to download. A VPN hides your IP address, but it does not make anything legal, and your Z-Library account still identifies you.

## Features

- **VPN required.** Every API call, cover, download and upload first checks that the default route (IPv4, and IPv6 if present) goes through a tunnel interface (`utun*`, `ipsec*`, `ppp*`, `tun*`, `wg*`). Works with any VPN provider. If the VPN drops, the UI is blocked and running downloads are cancelled.
- **Home page in the style of a streaming app.** Featured book, "Most popular", genre rows (fantasy, sci-fi, thrillers, history…) and a "Recommended for you" row. Editions of the same book are grouped into one card.
- **Search** as you type, with language, format and year filters. The filters are saved on the server (English + EPUB by default). Click any author name to see only that author's books.
- **Book page** with language, format, size, publisher and synopsis. The download button gets the current edition; a dropdown next to it lists the other editions (other languages and formats).
- **Downloads** run in the background into `~/Books/Booklix/`. After downloading, the app reads `dc:language` from the EPUB and warns you if it does not match the language Z-Library reported. Downloading a book you already have reuses the file and does not use up your daily limit.
- **Send to Kobo**
  - **USB:** if a Kobo is plugged in, the book is copied straight to it (as KEPUB if [`kepubify`](https://pgaskin.net/kepubify/) is installed), then you can eject it from the app.
  - **Browser:** without a cable, open [send.djazz.xyz](https://send.djazz.xyz) in the Kobo browser and type the 4-letter code into the app; the upload goes through the VPN.
  - Several books can be sent at once.
- **My library** has three tabs, all with multi-select and bulk actions:
  - downloaded books (with covers taken from the EPUB, send to Kobo, delete to the macOS Trash);
  - liked books;
  - books on your Kobo, read-only from `KoboReader.sqlite`, with their reading status.
- **Recommendations with Gemini** (optional, `gemini-flash-lite-latest`). The model picks the featured book and the "Recommended for you" row from your likes, the books you finished on your Kobo, your downloads and what is popular. It never suggests books you already have.
- **Browser history works.** Search, filters, open books and library tabs are all in the URL. The in-app "Back" button behaves exactly like the browser's.

## Requirements

- **macOS.** The app relies on `route`, the Keychain, `/Volumes` and `diskutil`.
- **A VPN client** that routes all traffic through a tunnel interface.
- **Python 3.12+** with [uv](https://docs.astral.sh/uv/).
- **Node.js 20+** and npm, to build the frontend.
- **A Z-Library account.** Search and downloads need a login; the popular list and book details work without one.
- **Optional:**
  - a Gemini API key, from [Google AI Studio](https://aistudio.google.com/apikey), for recommendations;
  - `kepubify` (`brew install kepubify`) to convert books to KEPUB when copying them over USB.

## Getting started

```bash
git clone https://github.com/ruimendes29/booklix.git
cd booklix
uv sync
(cd web && npm install && npm run build)
uv run booklix          # opens http://localhost:8000
```

Then sign in to Z-Library from the avatar menu. Your password is only sent to Z-Library; only the session tokens are stored, in the macOS Keychain. To get recommendations, add your Gemini key from the avatar menu under **Recommendations (Gemini)**.

### Desktop app (Windows)

`booklix-desktop` opens the app in its own window (pywebview + Edge WebView2): it rebuilds the frontend only when `web/src` changed, starts the server, and connects Surfshark if the VPN is down (it presses Quick-connect in the Surfshark app through Windows UI Automation, since Surfshark has no CLI on Windows). Closing the window stops the server and disconnects Surfshark again, but only if the app was the one that connected it. On Windows the VPN check looks at the adapter Windows picks for a public IP (WireGuard, OpenVPN, TAP, Wintun…), deleted books go to the Recycle Bin, and a Kobo is found on any drive letter.

### Development

```bash
uv run uvicorn --factory booklix.server:build --host 127.0.0.1 --port 8000   # API
(cd web && npm run dev)                                                          # Vite on 127.0.0.1:5173, proxies /api
```

### Tests

```bash
uv run pytest            # backend
(cd web && npm test)     # frontend (Vitest)
```

The form rules live in `shared/rules.json`. The backend (`rules.py`) and the frontend (`rules.js`) both apply them, and the same cases in `shared/cases.json` run in both test suites.

## How it works

```
Browser (Vue 3 + Vuetify)  ──►  FastAPI on 127.0.0.1:8000  ──VPN check on every request──►  Z-Library API (/eapi)
       only talks to                    │                                               ├─►  cover CDN (proxied)
       localhost                        │                                               ├─►  send.djazz.xyz (Kobo)
                                        │                                               └─►  Gemini API (optional)
                                        └── ~/Books/Booklix, ~/.config/booklix, Keychain, /Volumes/KOBOeReader
```

- The browser never talks to Z-Library or any other site directly. Covers are proxied too, and the proxy only accepts the Z-Library cover CDN.
- **Security of the local server:**
  - it only listens on `127.0.0.1`;
  - it only accepts `Host: localhost`/`127.0.0.1` (protection against DNS rebinding);
  - every action has to be a JSON request, so other websites cannot trigger downloads.
- **Z-Library API:** the app uses the JSON API of the Android app. It filters neither by category nor by author, so genre rows and author pages are built from searches and then filtered by the category and author fields.

## Where your data lives

| What | Where |
| --- | --- |
| Downloaded books | `~/Books/Booklix/` |
| Likes, Kobo snapshot, search filters | `~/.config/booklix/*.json` |
| Cover cache | `~/.cache/booklix/covers/` |
| Z-Library session tokens, Gemini key | macOS Keychain, service `booklix` |

**Privacy note:** recommendations send the titles and authors of your likes, Kobo books and downloads to Google, linked to the account that owns the API key. The VPN does not hide that.

## Project layout

```
src/booklix/     FastAPI server, Z-Library client, VPN guard, downloads, Kobo, recommendations
web/src/          Vue 3 + Vuetify frontend (views, components, router)
shared/           Validation rules and test cases shared by backend and frontend
tests/            Pytest suite and recorded API fixtures
```

## Known limitations

- macOS only.
- The Z-Library domain (`z-lib.gd` by default, overridable with `ZLIB_DOMAIN`) and its API change from time to time.
- Sending several books through the browser is one book at a time, because send.djazz.xyz keeps only one file per code.
- Grouping editions and matching Kobo books to Z-Library rely on titles and author names, so the occasional mismatch is possible.
