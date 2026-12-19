# PunarKoota: One Village, Shared Pocket

**Group buying for villages, ordered by chat or voice in five languages.**
Team GramCart · Tech4Bharat hackathon · Problem 5.2: Village Group Buying

![Python](https://img.shields.io/badge/python-3.10%2B-blue) ![Dependencies](https://img.shields.io/badge/backend-standard%20library%20only-green) ![Database](https://img.shields.io/badge/database-SQLite-lightgrey) ![Languages](https://img.shields.io/badge/languages-EN%20%7C%20KN%20%7C%20TE%20%7C%20HI%20%7C%20TA-orange)

> **Status: hackathon prototype.** It runs end to end on a laptop with demo data. See [Limitations](#limitations-read-this-first) before using it with real money or real households.

## The idea

Neighbours in a village pool their grocery lists, a **Seller** (wholesaler) quotes one wholesale price for the whole village basket, a **Delivery Partner** from the village approves the best quote and delivers, and every household pays less than the local shop price.

A villager only needs a phone browser: type or **speak** the order ("2 kg rice, half kg sugar") in English, Kannada, Telugu, Hindi or Tamil. The bot answers in the same language, reads every reply aloud, and shows the **Punarkoota price** (the shop price appears only in brackets).

## Screenshots

### Villager (customer app)

| Chat order | My orders | UPI QR payment |
|:--:|:--:|:--:|
| ![Customer chat](docs/screenshots/customer-chat.png) | ![Customer orders](docs/screenshots/customer-orders.png) | ![UPI QR](docs/screenshots/customer-upi-qr.png) |

### Delivery Partner portal

![Delivery Partner dashboard](docs/screenshots/delivery-partner-dashboard.png)
![Compare seller quotes and approve one](docs/screenshots/delivery-partner-compare-quotes.png)
![Delivery Partner orders](docs/screenshots/delivery-partner-orders.png)
![Delivery Partner payments](docs/screenshots/delivery-partner-payments.png)

### Seller portal

![Seller quotes](docs/screenshots/seller-my-quotes.png)
![Seller orders](docs/screenshots/seller-orders.png)

### Admin portal

![Admin overview](docs/screenshots/admin-overview.png)
![Admin orders and group buying](docs/screenshots/admin-orders.png)
![Admin finance](docs/screenshots/admin-finance.png)

*The screenshots show DEMO data created by `--demo` (clearly marked "DEMO" / "mock"). Seller prices in the demo are made-up numbers for illustration.*

## Features

- **Chat and voice ordering** in English, Kannada, Telugu, Hindi and Tamil (speech to text, text to speech, spelling repair, number words).
- **Only 22 sellable groceries**, taken from `data/punarkoota_price_sheet_v2_1.xlsx` (rice, dals, oil, salt, tea, coffee, sugar, chilli powder, wheat flour, jaggery and so on). Anything else gets a polite "not available" reply, spoken aloud.
- **Variety pictures and prices** with quantity maths (2 kg × price per kg).
- **Village group basket**: orders pool until the Delivery Partner closes the basket.
- **Seller quotes**, landed-cost comparison, an overpriced-quote flag and approval by the Delivery Partner.
- **Exact bill split**: wholesale cost + 3% hub fee + delivery share, to the rupee (`app/billing.py`, unit tested).
- **Payments**: Razorpay UPI (signature, gateway check and webhook), your own **UPI QR** when no gateway is configured, and Cash on Delivery recorded by the Delivery Partner after delivery.
- **Live tracking** with Leaflet, OpenStreetMap and OSRM routing.
- **Finance dashboards** for admin, seller and Delivery Partner, with CSV export for admin.
- **Simple portals** meant to be run by villagers: Delivery Partner 6 sections, Seller 5, Admin 7, with red menu badges and auto-refresh.
- **Activity log** of every admin, price, quote, approval, payment and delivery action.

## The three portals and the villager app

| Who | Open | What they do |
|---|---|---|
| **Villager** | `http://127.0.0.1:8000` | Chat or voice order, basket, pay (UPI or cash), track, reorder |
| **Delivery Partner** | `/portal.html` | Village orders, group basket, compare and approve quotes, payments, deliveries on a map |
| **Seller** | `/portal.html` | Own prices and stock, quote requests, orders to pack, earnings |
| **Admin** | `/portal.html` | Users, villages, grocery catalogue, all orders, finance, logs |

Sellers see the goods and quantities of an order, **never the household's name, phone or address**. Delivery Partners see only their own villages.

## How an order flows

```
Villager orders -> placed
  -> Delivery Partner closes the village basket -> confirmed
  -> Sellers send quotes -> Delivery Partner approves one -> processing
  -> Seller presses "Confirm order" -> ready
  -> Delivery Partner takes it -> assigned -> out for delivery -> delivered
  -> payment verified (UPI) or cash recorded after delivery (COD)
```

Money: **bill = wholesale + 3% hub fee + delivery share**. Platform revenue is the hub fee. Seller earnings are the accepted quote (items plus delivery). The Delivery Partner earns no commission in this prototype; a share of the hub fee is only a proposal.

## Tech stack

| Part | Choice |
|---|---|
| Backend | Python 3.10+, standard library only (`http.server`, `sqlite3`) |
| Database | SQLite file (`punarkoota.sqlite`), plain SQL |
| Front end | Static HTML, CSS and vanilla JavaScript, no build step, no npm |
| Speech and translation | Sarvam AI (`SARVAM_API_KEY`), optional offline Whisper fallback |
| Payments | Razorpay UPI (optional) or UPI QR; Cash on Delivery |
| Maps | Leaflet (bundled in `web/vendor`), OpenStreetMap, OSRM |

## Quick start (Windows, PowerShell)

1. Install Python 3.10 or newer from python.org and tick **Add Python to PATH**. Check with `python --version`.
2. Open PowerShell in the project folder (in File Explorer click the address bar, type `powershell`, press Enter).
3. Optional, for microphone features: `pip install -r requirements-voice.txt`. The app itself needs no packages.
4. Optional, set keys **in this window only** (never write keys in code or commit them):
   ```powershell
   $env:SARVAM_API_KEY = "your-sarvam-key"
   ```
5. Start with demo accounts (first run creates the database):
   ```powershell
   python scripts/run_server.py --demo
   ```
   Random demo passwords are printed and saved in `demo_credentials.txt` (git-ignored, local only).
   Next time use `python scripts/run_server.py` to keep your data.
6. Open `http://127.0.0.1:8000` for the villager chat, and `http://127.0.0.1:8000/portal.html` for staff.

Mac or Linux: use `python3` and `export SARVAM_API_KEY="..."`.
Port busy? `python scripts/run_server.py --port 8010`.

### Demo logins

`--demo` creates one admin (`admin`), one Delivery Partner (`collector1`, village `HOSAHALLI-01`) and four sellers (`dist1` to `dist4`). The usernames keep their original internal names; the screens show **Admin**, **Delivery Partner** and **Seller**. Passwords are random and in `demo_credentials.txt`. Never use `--demo` for real data.

### Five-minute demo

1. Villager: sign in (name + phone, village *Hosahalli (DEMO)*), type `2 kg rice and 1 kg sugar`, pick the rice variety, place the order.
2. Delivery Partner: **Village Orders** shows it; **Group Buying** → close the basket.
3. Sellers: **Quotations** → send prices.
4. Delivery Partner: **Quotations** → compare and approve one.
5. Seller: **Orders** → **Confirm order**.
6. Delivery Partner: **Deliveries** → take, start, deliver; **Payments** records cash for COD orders.
7. Admin: **Finance** shows sales, hub fee and seller earnings.

## Configuration

| Variable | Purpose |
|---|---|
| `SARVAM_API_KEY` | Speech to text, text to speech, translation |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | Razorpay UPI (use **test** keys first) |
| `RAZORPAY_WEBHOOK_SECRET` | Secret you also type in the Razorpay webhook settings |
| `DATABASE_PATH` | Database file, default `punarkoota.sqlite` |
| `PK_TZ_OFFSET_MIN` | Time zone for "today" in finance, default `330` (India) |

Without Razorpay keys the app shows the UPI QR in `web/img/upi_qr.png` (replace it with your own). Copy `.env.example` for reference; `.env` is git-ignored.

### Updating prices and photos

```powershell
python scripts/update_from_sheet.py data/punarkoota_price_sheet_v2_1.xlsx   # re-import a newer sheet
python scripts/fetch_images.py                                               # download product photos (needs internet)
```

## Project layout

```
app/        server, accounts, orders, marketplace, billing, sourcing, dialog, extract, intent, stt, tts, ...
data/       price sheet (Excel + JSON), catalogue, regional words, product images
scripts/    run_server.py, update_from_sheet.py, fetch_images.py, voice_order.py, benchmark_stt.py
tests/      unit tests (fixtures in tests/fixtures)
web/        index.html + js/chat.js (villager), portal.html + js/portal.js (staff), css, img, vendor
docs/       screenshots, detailed notes, speech benchmark notes
demo.py     offline end-to-end demo
```

## Tests

```powershell
python -m unittest discover -s tests -t .
```

127 tests, standard library only. Live microphone, Sarvam calls, a real Razorpay payment, real GPS and map tiles are **not** covered by automated tests.

## Security notes

- Passwords are stored as PBKDF2-SHA256 hashes. Sessions are hashed tokens in HttpOnly, SameSite=Strict cookies. Five wrong passwords lock a username for a minute.
- Roles are enforced on the server for every route; non-GET requests must be same-origin.
- API keys come only from environment variables. Nothing is hard-coded.
- **Payments are never marked paid on trust.** A screenshot, a UTR typed by the customer or a "I paid" message does not mark an order paid. UPI is confirmed only by the Razorpay backend check, and cash only by the Delivery Partner after delivery.
- Household details (name, phone, address) are hidden from sellers.

## Limitations (read this first)

- Villager sign-in is name + phone **without OTP** (prototype shortcut).
- With the UPI QR (no gateway) there is no automatic confirmation, so those orders stay "unpaid" until a real gateway or a bank check is added.
- Seller prices in the Excel sheet are **estimates**; replace them with real quotes before claiming savings.
- Kannada, Telugu, Hindi and Tamil wording (including the Seller and Delivery Partner labels) has not been reviewed by native speakers.
- No speech accuracy numbers are claimed here; see `docs/stt_results.md` for what was actually measured.
- Not tested: a real Razorpay payment, a real phone GPS, a live microphone, map tiles in the build sandbox.
- No WhatsApp integration yet (the web chat is built); no HTTPS in the dev server.

More history and earlier notes: [`docs/DETAILED_NOTES.md`](docs/DETAILED_NOTES.md).
