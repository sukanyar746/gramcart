"""Offline demo: replays saved transcripts through the whole pipeline. No WhatsApp or API keys needed.

Run:  python demo.py
"""
import os
import sys

from app.cycle import settle
from app.pipeline import Bot
from app.sourcing import SANITY_LIMIT
from app.storage import Store

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

VILLAGE = "HOSAHALLI-01"
DEMO_DB = "demo.sqlite"
SCRIPT = [
    ("Ramesh (Kannada)", "+91-90000-00001", "ನನಗೆ ಐದು ಕೇಜಿ ಅಕ್ಕಿ ಮತ್ತು ಎರಡು ಲೀಟರ್ ಅಡುಗೆ ಎಣ್ಣೆ ಬೇಕು", "1"),
    ("Laxmi (Telugu)", "+91-90000-00002", "నాకు ఐదు కిలోల బియ్యం, మూడు లీటర్ల నూనె కావాలి", "1"),
    ("Sunita (Hinglish)", "+91-90000-00003", "Bhaiya, 10 kilo rice aur 1 kilo cheeni likh lo", "1"),
]
OFF_TOPIC = ["What are you doing?", "I need a TV", "hmm ..."]


def line(title):
    print("\n" + "=" * 8, title, "=" * 8)


def main():
    if os.path.exists(DEMO_DB):
        os.remove(DEMO_DB)          # start the demo from a clean database file
    bot = Bot(Store(DEMO_DB))
    line("1. Voice notes (shown as transcripts) and confirmations")
    for who, phone, msg, answer in SCRIPT:
        print(f"\n{who}: {msg}")
        print("Bot:", bot.handle(phone, msg, village=VILLAGE).text)
        print(f"{who}: {answer}")
        print("Bot:", bot.handle(phone, answer, village=VILLAGE).text)

    line("2. Off-topic and unclear messages are handled safely")
    for msg in OFF_TOPIC:
        r = bot.handle("+91-90000-00001", msg, village=VILLAGE)
        print(f"\nVillager: {msg!r}\nBot [{r.intent}]: {r.text}")
    print("\nShopkeeper alerts:", [(e['kind'], e['detail']) for e in bot.store.events()])

    line("3. Basket closes: totals, mock quotes, best landed cost")
    result = settle(bot.store, None, VILLAGE, hub_fee_pct=0.03)
    print("Totals:", {k: v for k, v in result.totals.items()})
    for q in result.quotes:
        flag = f"  FLAGGED (>{int((SANITY_LIMIT - 1) * 100)}% above reference)" if q.flags else ""
        print(f"  {q.name:<48} items Rs {q.items_cost:>8.2f} + delivery Rs {q.delivery_fee:>3} = Rs {q.landed_total:>8.2f}{flag}")
    print("Chosen for shopkeeper approval:", result.chosen.name)

    line("4. Bills sent to each household")
    for phone, msg in result.messages.items():
        print(f"{phone}: {msg}")
    s = result.summary
    print(f"\nVillage: local Rs {s['local_total']}, paid Rs {s['pay_total']}, saved Rs {s['saved_total']} "
          f"(about Rs {s['saved_per_household']} per household)")
    if result.placeholder_prices:
        print("\nWARNING: these items still use PLACEHOLDER prices, so the savings above are NOT real:",
              ", ".join(result.placeholder_prices))
        print("Load real prices with: python scripts/import_prices.py data/prices.csv")
    print(f"Saved to {DEMO_DB} as cycle #{result.cycle_id} (open it with any SQLite viewer).")


if __name__ == "__main__":
    main()
