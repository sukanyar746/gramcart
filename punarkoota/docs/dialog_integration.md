# Ordering dialog: how the channel (A) plugs it in

`app/dialog.py` runs the whole order conversation: list the groceries, then **1 = confirm, 2 = change, 3 = hear again**,
repeated until the villager confirms. It does not care about the channel.

```python
from app.dialog import OrderDialog, save_confirmed
from app.stt import transcribe
from app.tts import synthesize
dialog = OrderDialog()                      # one object for the whole server

def on_message(phone, text=None, audio_path=None, lang=None):
    if audio_path:
        text = transcribe(audio_path, lang)  # lang = village language ("kn", "te", "hi"), better than auto-detect
    if dialog.wants(phone, text):            # open conversation, or the text lists groceries
        reply = dialog.handle(phone, text, lang)
        if reply.done:                       # confirmed: logged as an event
            save_confirmed(store, phone, village, reply.order)
        send_text(phone, reply.text)
        send_audio(phone, synthesize(reply.speech, lang or "en", codec="mp3"))   # optional voice reply
    else:
        send_text(phone, bot.handle(phone, text, lang).text)   # greetings, status, help, chit-chat as before
```

Notes
- State lives in memory per phone number. A server restart forgets unfinished orders.
- The bot only knows the 27 items in `data/punarkoota_price_sheet_v2.xlsx` (compiled into `data/price_sheet.json`). Anything else is ignored.
- For categories with several varieties (rice, toor dal, oil, salt, tea, coffee) `reply.images` holds `(variety_id, image_path, caption)`.
  On WhatsApp send each image with its caption (media message), then the text. The user answers with the number or the name.
- On confirm, `save_confirmed` logs one `order_confirmed` event. The DB basket and `data/catalog.json` still use the old 11 items
  (owned by C/A); switching them to the sheet items needs the team's agreement.
- `synthesize` uses Sarvam text to speech and needs `SARVAM_API_KEY`. WhatsApp voice replies: upload the mp3 as media, then send an audio message.
- Kannada, Telugu and Hindi strings in `app/messages.py` are not yet reviewed by a native speaker.

## Web app
The browser chat uses the same `OrderDialog`; see `app/server.py` (`chat_send`) for a complete example of calling `handle()`, saving with `save_confirmed`, and returning `reply.images`.
