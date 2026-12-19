# Detailed development notes (earlier README)

> Kept for reference. In the app the roles are now called **Seller** (older text: distributor) and **Delivery Partner** (older text: collector). Internal names (API routes, database tables, usernames such as `collector1` and `dist1`) are unchanged.

# PunarKoota: One Village, Shared Pocket

Team GramCart | Tech4Bharat (GAVS) hackathon | Problem 5.2: Village Group Buying

Neighbors pool their shopping lists by **voice note on WhatsApp** and buy staples at wholesale prices.
Villagers need nothing new: no app, no typing, no new device. This repo is the prototype.

## What works today (offline, no API keys)

| Step | Status |
|---|---|
| Intent detection (order, greeting, chit-chat, unsupported item, cancel, status, help, unclear) | Working, tested |
| Order extraction from transcripts (English, Hinglish, Kannada and Telugu in roman or native script) | Working, tested (rule-based) |
| Confirmation loop (1 = yes, 2 = no) and replies in the villager's language | Working (English complete; Kannada and Telugu for the core flow) |
| Shared village basket, totals, order removal and cancellation | Working, tested (SQLite database file) |
| Catalog, prices, price history and distributors stored in database tables (editable without code changes) | Working, tested |
| Settled cycles, quotes and bills saved per cycle (ready for a dashboard and payment tracking) | Working, tested |
| Placeholder-price warning on every result until real, sourced prices are loaded | Working, tested |
| Mock distributor quotes, landed-cost comparison, overpriced-quote flag | Working (mock data) |
| Bill split with hub fee and delivery share, exact to the rupee | Working, tested |
| Per-household savings message (Kannada, Telugu, English) | Working |

## Not built yet

- WhatsApp (or Telegram) webhook and audio download (the web chat is built; WhatsApp is not)
- Speech to text on real voice notes (`app/stt.py` is an untested wrapper; check Kannada and Telugu accuracy first)
- Lyzr or other LLM extraction (`app/llm_backend.py` has the output validator only)
- Shopkeeper approval message, simulated UPI or COD choice, voice (text to speech) replies, dashboard

## Real data

The app uses a real SQLite database file (`punarkoota.sqlite`, set with `DATABASE_PATH`). Tables: `users`, `orders`,
`items` (with prices), `price_history`, `distributors`, `cycles`, `quotes`, `bills`, `messages`, `events`.

```bash
python scripts/seed.py                                   # create the database, load the starter catalog
cp data/prices_template.csv data/prices.csv              # fill in real prices, one source per row
python scripts/import_prices.py data/prices.csv          # rows without a source are rejected
```

Every price keeps its source and date in `price_history`. Until an item has a sourced price, results show a
**PLACEHOLDER** warning. The mock distributors in `distributors` are still mock: replace them with real quotes
(or real distributor rows) when you have them.

Postgres or Supabase: the schema is plain SQL, so moving to a hosted database later is straightforward, but this
repo has only been tested on SQLite.

## Run it

```bash
python demo.py                          # replays three villagers through the whole cycle
python -m unittest discover -s tests -t .   # runs the tests (standard library only)
```

## Web app: villager chat + staff portals

One server, one database, three experiences. Plain Python and plain HTML/JS: **no Node, no npm, no build step.**

| Who | Open | What they do |
|---|---|---|
| Villager | `http://127.0.0.1:8000` | WhatsApp-style chat with the grocery bot (type or speak), pictures for varieties, order card, bill, savings |
| Admin | `http://127.0.0.1:8000/portal.html` | Grocery catalogue (add/edit/disable/delete), distributors, collectors, villages, dashboard, activity log |
| Distributor | same portal page | Own profile, own prices and stock, quote requests and quotes |
| Collector | same portal page | Own village: households, basket, quote comparison, approval, payments, delivery |

The chat reuses the existing `OrderDialog` (list, confirm, repeat, change, bill), speech to text (`app/stt.py`) and text to speech
(`app/tts.py`). Distributor choice uses the existing `sourcing.pick_best`, bills use `billing.split_bill`, settled cycles are saved with
`Store.save_cycle`. The web layer only collects real inputs and enforces who may do what.

### Steps to run (Windows, PowerShell)

1. Install Python 3.10 or newer from python.org (tick **Add Python to PATH**). Check: `python --version`.
2. Extract the ZIP, open PowerShell in the folder: in File Explorer open the `punarkoota` folder, click the address bar, type `powershell`, press Enter.
3. Install the one library the voice features need (everything else is built in):
   ```
   pip install requests
   ```
4. Put your Sarvam key in this PowerShell window (needed for voice in and voice out; typing works without it):
   ```
   $env:SARVAM_API_KEY="paste-your-key-here"
   ```
5. Start the app with **demo accounts** (the first run creates the database `punarkoota.sqlite` next to the code):
   ```
   python scripts/run_server.py --demo
   ```
   It prints the demo usernames and passwords and saves them in `demo_credentials.txt`. They are random and for local testing only.
   Next time, run `python scripts/run_server.py` (without `--demo`); the accounts and data are kept.
6. Open `http://127.0.0.1:8000` in Chrome or Edge for the villager chat. Allow the microphone when asked (it works on `127.0.0.1`).
7. Open `http://127.0.0.1:8000/portal.html` in another window for admin, distributor and collector logins.
8. Stop with `Ctrl+C`. If port 8000 is busy: `python scripts/run_server.py --port 8010`.

To let a teammate's phone on the same Wi-Fi open it: `python scripts/run_server.py --host 0.0.0.0`, then use `http://<your-laptop-IP>:8000`.
The microphone only works on `localhost` or HTTPS, so use a laptop browser for voice demos. There is no HTTPS in this prototype.

### Demo script (the full flow in about 5 minutes)

1. Admin: **Grocery Catalogue -> Add item** (for example "Ragi Flour", aliases `ragi flour, ragi hittu`). Use **Test the bot** to see it is already known.
2. Villagers: open the chat in two windows (one normal, one private), sign in as two different people in village *Hosahalli (DEMO)*, say or type
   `2 kg rice and 1 kg sugar`, choose the rice variety, press **Confirm order**.
3. Collector (`collector1`): **Household Orders** and **Group Basket** show both orders. Press **Close basket**.
4. Distributors (`dist1`, `dist2`, `dist3`): **Quote Requests**, open the request, adjust prices, **Submit quote**.
5. Collector: **Distributor Comparison** (recommended one is marked), **Approval** -> Approve. Bills are created.
6. Villager: **My orders** shows the bill; choose cash or UPI (simulated). Collector: **Payments** -> mark received, **Delivery and Collection** -> delivered.

### Roles and safety
- Passwords are stored only as PBKDF2 hashes. Sessions are HttpOnly, same-site cookies. Five wrong passwords lock a username for a minute.
- Every route checks the role on the server. Distributors only touch their own prices and quotes. Collectors only see their assigned villages.
  Collectors see masked phone numbers (last 4 digits only).
- An accepted quote cannot be changed. Every admin, price, quote, approval, payment and delivery action goes to the activity log (**Activity Logs**).
- **Villager sign-in is only name + phone, with no OTP.** That is a prototype shortcut: anyone who types a number can chat as that number.
- **UPI is simulated.** No payment gateway is connected. The collector records money received by hand. Nothing is marked paid automatically.
- **Prices:** shop prices and the *estimated* distributor prices come from the price sheet. Demo distributors (marked DEMO / mock) use
  reference price x a mock multiplier. Real distributors enter their own prices in the portal.
- Reference design: the chat look (green primary `#00BF6D`, rounded bubbles, chat tiles, bottom navigation, light/dark theme) follows the Flutter
  reference repository, recreated in HTML/CSS because that project is Flutter, not web.

### Web files
`app/server.py` (API + static files), `app/accounts.py` (login, roles, audit), `app/catalogue.py` (catalogue CRUD that feeds the bot),
`app/marketplace.py` (prices, baskets, quotes, approval, payments), `web/index.html` + `web/js/chat.js` (villager chat),
`web/portal.html` + `web/js/portal.js` (staff portals), `scripts/run_server.py`, `tests/test_portal.py`.

## Voice ordering (Role B)

Speak an order in Kannada, Telugu, Hindi or English. The bot lists your groceries, reads the list aloud, and asks you to
confirm, repeat, change or see the bill until you are happy.

### One-time setup (Windows, PowerShell)

1. Install Python 3.10 or newer from python.org. Tick "Add Python to PATH". Check with `python --version`.
2. Unzip the project. Open PowerShell in the folder that contains `app` and `scripts` (type `dir` and check).
3. Install the voice libraries: `pip install -r requirements-voice.txt`
4. Get a Sarvam API key from the Sarvam dashboard. Put it in an environment variable. **Never write it in a file or commit it.**
   - Only for this window: `$env:SARVAM_API_KEY = "paste-your-key-here"`
   - Kept for next time: `setx SARVAM_API_KEY "paste-your-key-here"`, then close and reopen PowerShell.
   - Mac or Linux: `export SARVAM_API_KEY="paste-your-key-here"`
   - Without a key, speech to text uses the offline Whisper backup (slower, less accurate for Kannada and Telugu, and
     it downloads a model the first time, so you need internet once). Voice replies need the key.

### Check the microphone first (2 minutes, do this before every demo)

```
python scripts/voice_order.py --list-mics
python scripts/voice_order.py --test-mic --lang kn
```
`--list-mics` shows numbered microphones. Pick your laptop microphone or headset (not "Stereo Mix" or an output device).
`--test-mic` records 5 seconds, plays them back, and shows what speech to text heard. If you do not hear yourself
clearly, add `--mic NUMBER` (for example `--test-mic --lang kn --mic 2`) until it is clear.

### Order by voice

```
python scripts/voice_order.py --lang kn
```
Use `--lang te`, `--lang hi` or `--lang en`. Naming your language is more accurate than auto-detect.
Add `--mic 2` to pick a microphone, `--no-speak` to turn off voice replies, `--save list.csv` to save the confirmed list.

1. The bot says what to do. Press **Enter** on the empty line and speak. Wait for "Listening... speak now".
2. Say the whole order in one go, with as many items as you like, for example "2 kg rice, 1 litre milk, 3 kg sugar and
   a packet of tea". Pauses to think are fine. Hold the microphone 15 to 30 cm away. **Press Enter when you finish**, or
   stay quiet for 4 seconds and it stops by itself (up to 90 seconds in total). Watch the `level [###-------]` bar move.
   Long orders are cut at your pauses before speech to text, because Sarvam's quick service takes about 30 seconds at a time.
3. It shows `I heard: "..."` and your list. Items marked `*` are not in our price list yet. The shopkeeper will check them.
4. Say or type a number:

| Say or type | What happens |
|---|---|
| **1** | Confirm the order |
| **2** | Hear the list again |
| **3** | Change it: 1 add or change an item, 2 remove an item, 3 start again, 4 back to the list |
| **4** | See the estimated bill (local shop price, village basket price, possible saving) |

The menu repeats until you confirm with 1. Then it says "Your order is confirmed. Thank you!" and stops. Type `q` any time to stop. You can type instead of speaking.

### If something goes wrong

| Problem | What to do |
|---|---|
| "I did not hear anything" | Wrong or muted microphone. Run `--list-mics`, then `--test-mic --mic NUMBER`. Check Windows Settings > Privacy > Microphone is on. |
| "Very quiet" | Move closer, raise the input volume in Windows Sound settings, or pick another microphone. |
| It stops too early | Add `--silence 6` so it waits 6 seconds of quiet before stopping, or press Enter yourself when you finish. |
| Wrong words in `I heard` | Say it slowly and clearly, one order at a time, in a quiet room. Check you passed the right `--lang`. Send the file in `audio/` to Role B. |
| "No grocery items found" | The words were not recognised as groceries. Try again, or type it. Send the heard text to Role B. |
| "Speech to text failed ... Sarvam" | Check internet and the key (`echo $env:SARVAM_API_KEY` should not be empty). A 401 or 403 means a wrong key; 429 means no credits left. |
| "offline Whisper is not available" | The key is missing or Sarvam failed, and Whisper is not installed: `pip install faster-whisper "av<17"`. |
| No voice reply | Needs the Sarvam key and internet. The text is still shown. |

Everything is tested with typed text and recorded audio; the checks that need your own microphone are the steps above.

## Price sheet, varieties and prices (Role B)

The bot sells **only the items in `data/punarkoota_price_sheet_v2.xlsx`** (27 items). Rules:

- **Varieties:** if the user says only "rice", "toor dal", "oil", "salt", "tea" or "coffee", the bot shows the varieties
  with a picture, the shop price and the group price, and asks for the number (or the name). Saying "basmati rice" skips the question.
  On the laptop the pictures open in your browser; on WhatsApp send each `reply.images` entry as an image with its caption.
- **Prices:** the sheet price is per 1 kg, 1 litre or 100 g (tea and coffee). The bot multiplies by the quantity:
  2 kg Basmati = 2 x 138 = Rs 276, 250 g Tata Tea = 2.5 packs x 56 = Rs 140. "Shop price" is the average of the sheet's
  low and high shop price, "group price" is the best distributor price. Option 4 shows both and the saving.
- **Distributor prices in the sheet are estimates** (see its Notes sheet). Replace them with real quotes before any demo claim.
- **Update prices:** edit the Excel, then run `python scripts/import_price_sheet.py data/punarkoota_price_sheet_v2.xlsx`.
- **Pictures:** `python scripts/make_variety_images.py` draws simple generic pictures into `data/images/`. For a real product photo,
  save it as `data/images/<variety_id>.jpg` (for example `basmati_rice.jpg`); it is used instead of the drawing.

## How it works

```
voice note -> speech to text -> intent -> extract items -> confirm (1/2)
          -> village basket -> cutoff -> mock quotes -> best landed cost
          -> shopkeeper approval -> bill split -> savings message
```

- **Intent first.** Every message is classified before items are read, so "What are you doing?" or "I need a TV"
  never creates an order. Unsupported requests alert the shopkeeper.
- **Never guess.** A missing quantity triggers a question. An assumed unit lowers confidence. Unknown words are not
  turned into items.
- **Money is plain code.** Totals, discounts, hub fee and delivery split live in `app/billing.py` with tests, not in
  an LLM. The pitch example (40 households, Rs 800 basket, 12% discount, 3% hub fee, Rs 1,200 delivery) is a unit test
  and gives Rs 1,795 saved, about Rs 45 per household.

## Honest notes

- **Starter prices are placeholders** (`data/catalog.json`). Load real, sourced prices before quoting any savings.
  Distributors are mocks until you add real ones.
- Kannada and Telugu reply templates and item names need review by a native speaker.
- The rule-based extractor covers common phrasings, not every dialect. That is why an LLM backend with validation is
  planned.

## Layout

```
app/        server, accounts, catalogue, marketplace, catalog, extract, intent, pipeline, storage, sourcing, billing, cycle, messages, stt, tts, audio, dialog, grocery, llm_backend
data/       catalog.json (starter data), price_sheet.json (from the price Excel), images/ (variety pictures), distributors.json (mock), prices_template.csv, messages_expected.json
scripts/    seed.py, import_prices.py, voice_order.py (talk to the bot), benchmark_stt.py
tests/      unit tests
demo.py     offline end-to-end demo
```

## New in this version (payments, finance, maps, Tamil)

### What was added
- **Grocery validation** (`app/vocab.py`): a grocery that is not on the list gets *"Sorry, this item is currently not available in our grocery list. Please try another available grocery item."*; a non-grocery thing (fridge, TV, washing machine, mobile, furniture, vehicles...) gets *"Sorry! Punarkutta currently accepts only grocery orders. Please ask me about grocery items."* Works in English, Kannada, Telugu, Hindi and Tamil. Nothing is ever substituted. Milk is **not** in the price sheet, so it is refused until the admin adds it under *Grocery Catalogue → Add item*.
- **Tamil** everywhere: speech (`ta-IN`), names and aliases (`data/regional.json`), number words, units, bot replies, voice output. Kannada/Telugu/Hindi regional spellings and small spelling slips are also corrected (for example `sakare` → `sakkare`).
- **Chat basket**: "add 1 litre milk", "increase sugar", "make sugar 3 kg", "remove sugar", "how much is the total?", "place the order" → pick Cash on Delivery or UPI. The card also has +, −, remove and Clear buttons.
- **Orders**: `customer_orders`, `order_events`, `payments`, `customer_profiles`, `collector_location` tables (created automatically). Lifecycle: placed → confirmed → distributor processing → ready → collector assigned → out for delivery → delivered (or cancelled). Customers see history, details, tracking, reorder, cancel (before the basket closes).
- **Payments**: COD (collector records cash only after delivery). UPI through Razorpay: server creates the order, verifies the signature, asks Razorpay to confirm the payment is *captured for the right amount*, and also accepts the signed webhook. A screenshot or the customer's word never marks anything paid. UPI can only be paid once the final bill exists (after the distributor is approved).
- **Finance dashboards** (Finance / Earnings / Collections pages): KPIs, Cash-vs-UPI pie, daily bars, month overview, day comparison, completed/cancelled stats, date and month navigation, method and status filters, distributor-wise and collector-wise tables, transactions, CSV export (admin). Definitions are shown on the page.
- **Maps**: Leaflet (bundled in `web/vendor`) + OpenStreetMap + OSRM routing. Customer saves a delivery location; collector gets a Deliveries Map with next-stop route and navigation links; admin and distributor get Live Tracking. Location is shared only while an order is *out for delivery*, and permission-denied / GPS-failure messages are shown.
- **Logo** on sign-in, chat, portal navigation and the browser tab.

### Environment variables (never put keys in code)
PowerShell, in the same window you start the server from:
```powershell
$env:RAZORPAY_KEY_ID = "rzp_test_xxxxxxxx"          # from Razorpay dashboard -> Settings -> API Keys (use TEST mode first)
$env:RAZORPAY_KEY_SECRET = "xxxxxxxxxxxx"
$env:RAZORPAY_WEBHOOK_SECRET = "choose-a-long-random-text"   # same text you type in Razorpay -> Webhooks
$env:PK_TZ_OFFSET_MIN = "330"                         # optional, India time (default)
python scripts/run_server.py --demo
```
Without the Razorpay keys UPI is switched off and the bot says so; Cash on Delivery keeps working. Webhook URL to register in Razorpay (needs a public https address, for example from a tunnel): `https://YOUR-ADDRESS/api/payments/razorpay/webhook`, events `payment.captured` and `payment.failed`. Test mode uses fake money. Go live only after Razorpay approves your business KYC.
Existing: `SARVAM_API_KEY` for speech (see the earlier sections).

### Maps and billing
No key is needed: OpenStreetMap tiles and the public OSRM server are free but meant for light use (a demo or one village). For a real launch use a paid provider (Google Maps Platform needs a billing account and an API key restricted to your domain; Mapbox and OpenRouteService also work) and change `TILES` and the route URL in `web/js/maps.js`. Live location is refreshed by polling every 5 seconds (no WebSocket needed).

### API added
`GET /api/orders`, `GET /api/orders/<id>`, `POST /api/orders/<id>/{cancel,status,cod-collected,reorder}`, `POST /api/orders/<id>/upi/{create,verify}`, `GET /api/orders/<id>/track`, `POST /api/payments/razorpay/webhook`, `GET /api/payments/config`, `GET|PUT /api/my/location`, `POST /api/chat/basket`, `POST /api/collector/location`, `GET /api/collector/deliveries`, `GET /api/monitor`, `GET /api/finance`, `GET /api/finance/export`.

### Not verified here
Live microphone and Sarvam speech, a real Razorpay payment, real GPS on a phone, and map tiles / road routes (blocked in the build sandbox, the straight-line fallback was checked). Kannada, Telugu, Hindi and Tamil wording has not been reviewed by a native speaker. WhatsApp and the Whisper benchmark are still pending.

---

## Version 2 additions (payments, finance, Tamil, maps)

### New features
- **Grocery validation.** An item that is a grocery but not on the menu gets the exact "not available" reply. A non-grocery item (fridge, TV, washing machine, mobile, furniture, vehicles ...) gets "Punarkutta currently accepts only grocery orders". Nothing is ever substituted. Word lists are in `app/vocab.py`.
- **Languages.** English, Kannada, Telugu, Hindi and **Tamil** (speech `ta-IN`, names, number words, units, replies). Spelling slips ("sakare", "chakkarai") are repaired by `Catalog.correct`. Kannada, Telugu, Hindi and Tamil texts are **not reviewed by a native speaker yet**.
- **Chat basket.** "add one litre milk", "increase sugar by 1", "make sugar 3 kg", "remove sugar", "how much is the total?", "I want to place the order", then Cash on Delivery or UPI. The basket card also has +, - and remove buttons and Clear.
- **Orders.** My orders shows history, details, tracking, reorder, cancel (before the village basket closes) and Pay by UPI. Staff see Customer Orders. Status: placed, confirmed, distributor processing, ready, collector assigned, out for delivery, delivered, cancelled.
- **Finance.** Admin, distributor and collector dashboards (Finance / Earnings / Collections) with SVG charts, date and month navigation, method and status filters, transaction history and an admin CSV export. Definitions are shown on the page.
- **Maps.** Customer delivery location (GPS or tapping the map), live tracking, collector route and navigation link, admin and distributor Live Tracking.

### Environment variables (never put these in code or in Git)
| Variable | What it is |
|---|---|
| `RAZORPAY_KEY_ID` | Razorpay key id (starts with `rzp_test_` for test mode) |
| `RAZORPAY_KEY_SECRET` | Razorpay secret, stays on the server only |
| `RAZORPAY_WEBHOOK_SECRET` | Secret you type when creating the webhook in the Razorpay dashboard |
| `SARVAM_API_KEY` | Speech to text and text to speech (as before) |
| `PK_TZ_OFFSET_MIN` | Time zone for "today" in finance, default `330` (India) |

PowerShell, for this window only:
```powershell
$env:RAZORPAY_KEY_ID="rzp_test_xxxxxxxx"
$env:RAZORPAY_KEY_SECRET="your_test_secret"
$env:RAZORPAY_WEBHOOK_SECRET="your_webhook_secret"
python scripts/run_server.py --demo
```
Without the Razorpay keys, UPI is switched off and the bot offers Cash on Delivery only.

### How UPI is verified
1. The customer picks UPI when ordering. The money is requested **after** the distributor is approved, because only then is the final bill known (My orders, Pay by UPI).
2. The server creates a Razorpay order for the bill amount (the browser never sends an amount).
3. After checkout the server checks the HMAC signature **and** asks Razorpay for the payment, which must be `captured` for the exact amount. Only then is the order marked paid. Failed and pending states are stored and shown.
4. Webhook (backup): in Razorpay Dashboard add `https://YOUR-PUBLIC-URL/api/payments/razorpay/webhook`, event `payment.captured` and `payment.failed`, with the same secret as `RAZORPAY_WEBHOOK_SECRET`. A local server needs a tunnel such as ngrok for this.
5. A screenshot or "I paid" never marks anything paid. UPI cannot be marked by hand by a collector. Cash is recorded by the collector only after delivery.
Use Razorpay **test mode** keys first (no real money). Going live needs Razorpay KYC.

### Maps and billing
No API key is needed. The maps use Leaflet (included in `web/vendor`), OpenStreetMap tiles and the public OSRM route server. These are free but meant for light use; for production, use a paid tile and routing provider. Google Maps can replace them (Maps JavaScript API and Directions API, a billing account is required and the key must be restricted to your domain). Live location is refreshed every 5 seconds by polling (the Python standard library has no WebSocket server). The collector's position is stored and shown only while an order is **out for delivery**. Browsers allow GPS only on `localhost` or HTTPS.

### Honest limits
Not tested here: a real Razorpay payment, real GPS, the microphone and live Sarvam calls. Milk is not in the price sheet, so it is refused until an admin adds it in Grocery Catalogue. Map tiles could not be loaded in the test sandbox.

### Database changes
New tables: `customer_orders`, `order_events`, `payments` (unique gateway ids), `customer_profiles`, `collector_location`. Existing tables are unchanged.

## Version 2.1 changes (new Excel `punarkoota_price_sheet_v2_1.xlsx`)

- **Only the Excel's 22 items are orderable** (rice, toor dal, chana/moong dal, oil, salt, tea, coffee, sugar, chilli, wheat flour, jaggery). Vegetables and anything else get the spoken reply "this item is not available in Punarkoota"; non-grocery things (TV, fridge...) get a spoken request to ask for a grocery item.
- **Prices:** the bot shows the **Punarkoota price**; the shop price appears only in (brackets) and is never spoken.
- **Every bot reply is spoken** (speaker icon at the top of the chat turns it off/on). Buttons, payment words, order status and units follow the chosen language (English, Kannada, Telugu, Hindi, Tamil).
- **Photos:** links from the Excel are in `data/image_urls.json`. The server downloads them into `data/images/` when it starts (needs internet), or run `python scripts/fetch_images.py` once. A link that fails keeps the drawn picture.
- Re-import a newer sheet: `python scripts/update_from_sheet.py <file.xlsx>`; existing databases refresh automatically on next start (prices an admin edited by hand are kept).
- Dark theme: only colour fixes for order cards, basket buttons, history, tracking and badges.
- Distributor button is now "Confirm order (ready for collector)"; the collector then takes it and delivers.
- Tests: `tests/test_sheet.py` checks the real sheet; other tests use a fixed copy in `tests/fixtures`.

## Version 2.2 changes

- **Simplified portals.** Collector: Home, Village Orders, Group Buying, Quotations, Payments, Deliveries. Distributor: Home, Inventory, Quotations, Orders, Earnings. Admin: Overview, Users, Villages, Grocery Catalogue, Orders & Group Buying, Finance, Reports & Logs. Related old pages are now tabs inside these sections (old links still work). Profile and settings are under the person icon at the top right. Larger buttons and one-line hints on every screen. No backend rule was removed.
- **UPI QR.** `web/img/upi_qr.png` is your QR. When a customer chooses UPI (and no Razorpay keys are set) the app shows the QR, the amount and a box for the UPI reference number. The reference is saved on the order timeline for staff. **The order is never marked paid from the QR or the typed number**; only Razorpay server verification can do that. Replace the file to change the QR.

## Version 2.3 changes

- **Connected portals.** A new order is visible at once to the collector, the admin and every distributor (the distributor sees the goods and quantities, never the household's name, phone or address). Each order screen says what happens next and who does it: collector closes the basket -> distributors send prices -> collector approves one -> that distributor packs and presses Confirm order -> collector takes it, starts delivery and marks delivered -> customer sees every step. `tests/test_enhancements.py::ConnectivityTest` follows one order through all four portals.
- **Logout** is now a button in the top bar of the customer app (also still in Profile).

## Version 2.4 changes

- Red numbers on the portal menus show what is waiting for that person (collector: new orders, quotes to approve, deliveries; distributor: new orders to price or pack, requests without your quote; admin: open orders). The order lists refresh every 12 seconds by themselves.
- Collector "Quotations" is one screen: compare the distributors' prices and approve one.
