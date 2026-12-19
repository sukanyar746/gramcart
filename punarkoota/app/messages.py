"""Reply templates. English is complete. Kannada and Telugu cover the core flow.

NOTE: Kannada and Telugu strings must be reviewed by a native speaker before
any demo. Missing keys fall back to English.
"""
from __future__ import annotations

from .catalog import Catalog

UNIT_NAMES = {
    "kg": {"en": "kg", "kn": "ಕೆಜಿ", "te": "కిలో", "hi": "किलो"},
    "g": {"en": "g", "kn": "ಗ್ರಾಂ", "te": "గ్రాములు", "hi": "ग्राम"},
    "litre": {"en": "litre", "kn": "ಲೀಟರ್", "te": "లీటర్", "hi": "लीटर"},
    "packet": {"en": "packet", "kn": "ಪ್ಯಾಕೆಟ್", "te": "ప్యాకెట్", "hi": "पैकेट"},
    "ml": {"en": "ml", "kn": "ಎಂಎಲ್", "te": "ఎంఎల్", "hi": "एमएल"},
    "piece": {"en": "piece", "kn": "ಪೀಸ್", "te": "పీస్", "hi": "पीस"},
}

T = {
    "greeting": {
        "en": "Hello! I'm PunarKoota. Tell me what you need, for example: five kilos of rice.",
        "kn": "ನಮಸ್ಕಾರ! ನಾನು ಪುನರ್‌ಕೂಟ. ನಿಮಗೆ ಬೇಕಾದದ್ದನ್ನು ಹೇಳಿ, ಉದಾಹರಣೆ: ಐದು ಕೆಜಿ ಅಕ್ಕಿ.",
        "te": "నమస్కారం! నేను పునర్‌కూట. మీకు కావలసినవి చెప్పండి, ఉదాహరణ: ఐదు కిలోల బియ్యం.",
    },
    "chitchat": {
        "en": "I'm PunarKoota, an AI helper that lets your village buy groceries together at lower prices. "
              "Tell me what you need, for example: five kilos of rice.",
        "kn": "ನಾನು ಪುನರ್‌ಕೂಟ, ನಿಮ್ಮ ಹಳ್ಳಿಯವರು ಒಟ್ಟಾಗಿ ಕಡಿಮೆ ಬೆಲೆಗೆ ದಿನಸಿ ಖರೀದಿಸಲು ಸಹಾಯ ಮಾಡುವ AI ಸಹಾಯಕ. "
              "ನಿಮಗೆ ಬೇಕಾದದ್ದನ್ನು ಹೇಳಿ, ಉದಾಹರಣೆ: ಐದು ಕೆಜಿ ಅಕ್ಕಿ.",
        "te": "నేను పునర్‌కూట, మీ ఊరివారు కలిసి తక్కువ ధరకు సరుకులు కొనడానికి సహాయపడే AI సహాయకుడిని. "
              "మీకు కావలసినవి చెప్పండి, ఉదాహరణ: ఐదు కిలోల బియ్యం.",
    },
    "confirm": {
        "en": "Your order: {items}. Is this correct? Reply 1 for yes, 2 for no.",
        "kn": "ನಿಮ್ಮ ಆರ್ಡರ್: {items}. ಸರಿಯೇ? ಹೌದು ಎಂದರೆ 1, ಇಲ್ಲ ಎಂದರೆ 2 ಕಳುಹಿಸಿ.",
        "te": "మీ ఆర్డర్: {items}. సరైనదేనా? అవును అయితే 1, కాదు అయితే 2 పంపండి.",
    },
    "confirmed": {
        "en": "Done! Your order is added to the village basket. {households} households have joined so far.",
        "kn": "ಆಯಿತು! ನಿಮ್ಮ ಆರ್ಡರ್ ಹಳ್ಳಿಯ ಬುಟ್ಟಿಗೆ ಸೇರಿಸಲಾಗಿದೆ. ಇಲ್ಲಿಯವರೆಗೆ {households} ಮನೆಗಳು ಸೇರಿವೆ.",
        "te": "అయింది! మీ ఆర్డర్ ఊరి బుట్టలో చేర్చబడింది. ఇప్పటివరకు {households} ఇళ్లు చేరాయి.",
    },
    "rejected": {
        "en": "Okay, cancelled. Please tell me your order again.",
        "kn": "ಸರಿ, ರದ್ದುಪಡಿಸಲಾಗಿದೆ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ.",
        "te": "సరే, రద్దు చేశాను. దయచేసి మళ్లీ చెప్పండి.",
    },
    "ask_qty": {
        "en": "How much {item} do you need?",
        "kn": "{item} ಎಷ್ಟು ಬೇಕು?",
        "te": "{item} ఎంత కావాలి?",
    },
    "unsupported": {
        "en": "Sorry, I can't order that yet. I've told the shopkeeper. You can ask for rice, dal, sugar, oil, salt, "
              "flour, tea, coffee or jaggery.",
        "kn": "ಕ್ಷಮಿಸಿ, ಅದನ್ನು ಇನ್ನೂ ಆರ್ಡರ್ ಮಾಡಲು ಆಗುವುದಿಲ್ಲ. ಅಂಗಡಿಯವರಿಗೆ ತಿಳಿಸಿದ್ದೇನೆ.",
        "te": "క్షమించండి, దాన్ని ఇంకా ఆర్డర్ చేయలేను. షాపు యజమానికి చెప్పాను.",
    },
    "unclear": {
        "en": "Sorry, I couldn't understand. Please send a voice note again, for example: five kilos of rice.",
        "kn": "ಕ್ಷಮಿಸಿ, ಅರ್ಥವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ, ಉದಾಹರಣೆ: ಐದು ಕೆಜಿ ಅಕ್ಕಿ.",
        "te": "క్షమించండి, అర్థం కాలేదు. దయచేసి మళ్లీ చెప్పండి, ఉదాహరణ: ఐదు కిలోల బియ్యం.",
    },
    "removed": {"en": "Removed. Your current order: {items}."},
    "nothing_to_remove": {"en": "You have nothing to remove right now."},
    "cancelled": {"en": "Your order has been cancelled."},
    "status": {"en": "Your order so far: {items}. {households} households have joined. The basket closes at the cutoff time."},
    "status_empty": {"en": "You have no confirmed order yet. {households} households have joined so far."},
    "price": {"en": "Exact savings are worked out after sellers send quotes. Rough estimate for your order: about Rs {estimate}."},
    "price_generic": {"en": "Exact savings are worked out after sellers send quotes. Tell me your order and I can give a rough estimate."},
    "help": {"en": "I've told the shopkeeper about this. They will contact you."},
    "bill": {
        "en": "Your bill: Rs {pay}. Local shop price: Rs {local}. You saved Rs {saved}!",
        "kn": "ನಿಮ್ಮ ಬಿಲ್ ₹{pay}. ಸ್ಥಳೀಯ ಅಂಗಡಿ ಬೆಲೆ ₹{local}. ನೀವು ₹{saved} ಉಳಿಸಿದ್ದೀರಿ!",
        "te": "మీ బిల్లు ₹{pay}. స్థానిక షాపు ధర ₹{local}. మీరు ₹{saved} ఆదా చేశారు!",
    },
    "bill_nosave": {"en": "Your bill: Rs {pay}. Local shop price: Rs {local}. No savings this time."},
}


def _m(en, kn, te, hi):
    return {"en": en, "kn": kn, "te": te, "hi": hi}


# Ordering dialog (app/dialog.py). Kannada, Telugu and Hindi: NOT yet reviewed by a native speaker.
T["ask_qty"]["hi"] = "{item} कितना चाहिए?"
T.update({
    "ask_order": _m("Tell me your grocery order, for example: 2 kg rice and 1 litre milk.",
                    "ನಿಮಗೆ ಬೇಕಾದ ಸಾಮಾನು ಹೇಳಿ, ಉದಾಹರಣೆ: 2 ಕೆಜಿ ಅಕ್ಕಿ ಮತ್ತು 1 ಲೀಟರ್ ಹಾಲು.",
                    "మీకు కావలసిన సరుకులు చెప్పండి, ఉదాహరణ: 2 కిలోల బియ్యం మరియు 1 లీటర్ పాలు.",
                    "आपको जो सामान चाहिए बताइए, जैसे: 2 किलो चावल और 1 लीटर दूध।"),
    "no_items": _m("I could not find any grocery items. Please say what you need, for example: 2 kg rice.",
                   "ಯಾವುದೇ ಸಾಮಾನು ಸಿಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ, ಉದಾಹರಣೆ: 2 ಕೆಜಿ ಅಕ್ಕಿ.",
                   "ఏ సరుకులూ దొరకలేదు. దయచేసి మళ్లీ చెప్పండి, ఉదాహరణ: 2 కిలోల బియ్యం.",
                   "कोई सामान नहीं मिला। कृपया दोबारा बताइए, जैसे: 2 किलो चावल।"),
    "list_title": _m("Your grocery list:", "ನಿಮ್ಮ ಸಾಮಾನು ಪಟ್ಟಿ:", "మీ సరుకుల జాబితా:", "आपकी सामान की सूची:"),
    "extra_note": _m("* Not in our price list yet. The shopkeeper will check it.",
                     "* ನಮ್ಮ ಬೆಲೆ ಪಟ್ಟಿಯಲ್ಲಿ ಇನ್ನೂ ಇಲ್ಲ. ಅಂಗಡಿಯವರು ಪರಿಶೀಲಿಸುತ್ತಾರೆ.",
                     "* మా ధరల జాబితాలో ఇంకా లేదు. షాపు యజమాని చూస్తారు.",
                     "* हमारी कीमत सूची में अभी नहीं है। दुकानदार जाँचेंगे।"),
    "confirm_menu": _m("Reply 1 to confirm the order, 2 to hear the list again, 3 to change it, 4 to see the bill.",
                       "ಆರ್ಡರ್ ಖಚಿತಪಡಿಸಲು 1, ಪಟ್ಟಿ ಮತ್ತೆ ಕೇಳಲು 2, ಬದಲಾಯಿಸಲು 3, ಬಿಲ್ ನೋಡಲು 4 ಹೇಳಿ.",
                       "ఆర్డర్ నిర్ధారించడానికి 1, జాబితా మళ్లీ వినడానికి 2, మార్చడానికి 3, బిల్లు చూడటానికి 4 చెప్పండి.",
                       "ऑर्डर पक्का करने के लिए 1, सूची दोबारा सुनने के लिए 2, बदलने के लिए 3, बिल देखने के लिए 4 बोलिए।"),
    "change_menu": _m("What do you want to do? 1 = add or change an item, 2 = remove an item, 3 = start again, 4 = go back to the list.",
                      "ಏನು ಮಾಡಬೇಕು? 1 = ಸಾಮಾನು ಸೇರಿಸಿ ಅಥವಾ ಬದಲಿಸಿ, 2 = ಸಾಮಾನು ತೆಗೆಯಿರಿ, 3 = ಮತ್ತೆ ಶುರು ಮಾಡಿ, 4 = ಪಟ್ಟಿಗೆ ಹಿಂತಿರುಗಿ.",
                      "ఏమి చేయాలి? 1 = సరుకు చేర్చండి లేదా మార్చండి, 2 = సరుకు తీసివేయండి, 3 = మళ్లీ మొదలుపెట్టండి, 4 = జాబితాకు తిరిగి వెళ్లండి.",
                      "क्या करना है? 1 = सामान जोड़ें या बदलें, 2 = सामान हटाएँ, 3 = फिर से शुरू करें, 4 = सूची पर वापस जाएँ।"),
    "bill_estimate": _m("Estimated bill: local shop price Rs {local}, village basket about Rs {pay}. You may save about Rs {saved}. "
                        "The final bill comes after seller quotes, and delivery is shared extra.",
                        "ಅಂದಾಜು ಬಿಲ್: ಸ್ಥಳೀಯ ಅಂಗಡಿ ಬೆಲೆ ₹{local}, ಹಳ್ಳಿಯ ಬುಟ್ಟಿ ಸುಮಾರು ₹{pay}. ನೀವು ಸುಮಾರು ₹{saved} ಉಳಿಸಬಹುದು. "
                        "ಅಂತಿಮ ಬಿಲ್ ಮಾರಾಟಗಾರರ ದರ ಬಂದ ನಂತರ, ಸಾಗಣೆ ವೆಚ್ಚ ಬೇರೆ.",
                        "అంచనా బిల్లు: స్థానిక షాపు ధర ₹{local}, ఊరి బుట్ట సుమారు ₹{pay}. మీరు సుమారు ₹{saved} ఆదా చేయవచ్చు. "
                        "తుది బిల్లు డిస్ట్రిబ్యూటర్ ధరలు వచ్చాక, రవాణా ఖర్చు వేరు.",
                        "अनुमानित बिल: स्थानीय दुकान का दाम ₹{local}, गाँव की टोकरी लगभग ₹{pay}। आप लगभग ₹{saved} बचा सकते हैं। "
                        "अंतिम बिल विक्रेताों के भाव आने के बाद, डिलीवरी खर्च अलग।"),
    "bill_estimate_nosave": _m("Estimated bill: local shop price Rs {local}, village basket about Rs {pay}. "
                               "The final bill comes after seller quotes, and delivery is shared extra.",
                               "ಅಂದಾಜು ಬಿಲ್: ಸ್ಥಳೀಯ ಅಂಗಡಿ ಬೆಲೆ ₹{local}, ಹಳ್ಳಿಯ ಬುಟ್ಟಿ ಸುಮಾರು ₹{pay}. ಅಂತಿಮ ಬಿಲ್ ಮಾರಾಟಗಾರರ ದರ ಬಂದ ನಂತರ.",
                               "అంచనా బిల్లు: స్థానిక షాపు ధర ₹{local}, ఊరి బుట్ట సుమారు ₹{pay}. తుది బిల్లు డిస్ట్రిబ్యూటర్ ధరలు వచ్చాక.",
                               "अनुमानित बिल: स्थानीय दुकान का दाम ₹{local}, गाँव की टोकरी लगभग ₹{pay}। अंतिम बिल विक्रेताों के भाव आने के बाद।"),
    "bill_none": _m("None of your items has a price yet, so I cannot estimate the bill. The shopkeeper will price them.",
                    "ನಿಮ್ಮ ಯಾವ ಸಾಮಾನಿಗೂ ಇನ್ನೂ ಬೆಲೆ ಇಲ್ಲ, ಅದಕ್ಕೆ ಬಿಲ್ ಅಂದಾಜು ಮಾಡಲು ಆಗುವುದಿಲ್ಲ. ಅಂಗಡಿಯವರು ಬೆಲೆ ಹೇಳುತ್ತಾರೆ.",
                    "మీ సరుకులకు ఇంకా ధర లేదు, అందుకే బిల్లు అంచనా వేయలేను. షాపు యజమాని ధర చెబుతారు.",
                    "आपके किसी सामान की कीमत अभी नहीं है, इसलिए बिल का अनुमान नहीं लगा सकता। दुकानदार कीमत बताएँगे।"),
    "bill_extras": _m("{n} item(s) marked * have no price yet and are not included.",
                      "* ಗುರುತಿನ {n} ಸಾಮಾನುಗಳಿಗೆ ಇನ್ನೂ ಬೆಲೆ ಇಲ್ಲ, ಅವನ್ನು ಸೇರಿಸಿಲ್ಲ.",
                      "* గుర్తు ఉన్న {n} సరుకులకు ఇంకా ధర లేదు, వాటిని చేర్చలేదు.",
                      "* वाले {n} सामान की कीमत अभी नहीं है, उन्हें शामिल नहीं किया।"),
    "ask_add": _m("Tell me what to add or change, for example: 3 kg sugar.",
                  "ಏನು ಸೇರಿಸಬೇಕು ಅಥವಾ ಬದಲಿಸಬೇಕು ಹೇಳಿ, ಉದಾಹರಣೆ: 3 ಕೆಜಿ ಸಕ್ಕರೆ.",
                  "ఏమి చేర్చాలి లేదా మార్చాలి చెప్పండి, ఉదాహరణ: 3 కిలోల పంచదార.",
                  "क्या जोड़ना या बदलना है बताइए, जैसे: 3 किलो चीनी।"),
    "ask_remove": _m("Which item should I remove?", "ಯಾವ ಸಾಮಾನು ತೆಗೆಯಬೇಕು?", "ఏ సరుకు తీసివేయాలి?",
                     "कौन सा सामान हटाना है?"),
    "removed_items": _m("Removed: {items}.", "ತೆಗೆದಿದ್ದೇನೆ: {items}.", "తీసివేశాను: {items}.", "हटा दिया: {items}।"),
    "remove_none": _m("I did not find that item in your list.", "ಆ ಸಾಮಾನು ನಿಮ್ಮ ಪಟ್ಟಿಯಲ್ಲಿ ಇಲ್ಲ.",
                      "ఆ సరుకు మీ జాబితాలో లేదు.", "वह सामान आपकी सूची में नहीं है।"),
    "list_empty": _m("Your list is now empty.", "ನಿಮ್ಮ ಪಟ್ಟಿ ಈಗ ಖಾಲಿಯಾಗಿದೆ.", "మీ జాబితా ఇప్పుడు ఖాళీగా ఉంది.",
                     "आपकी सूची अब खाली है।"),
    "pick_again": _m("Please reply with {options}.", "ದಯವಿಟ್ಟು {options} ಹೇಳಿ.", "దయచేసి {options} చెప్పండి.",
                     "कृपया {options} बोलिए।"),
    "order_done": _m("Your order is confirmed. Thank you!", "ನಿಮ್ಮ ಆರ್ಡರ್ ಖಚಿತವಾಗಿದೆ. ಧನ್ಯವಾದಗಳು!",
                     "మీ ఆర్డర్ నిర్ధారించబడింది. ధన్యవాదాలు!", "आपका ऑर्डर पक्का हो गया। धन्यवाद!"),
    "stopped": _m("Okay, stopped. Nothing was ordered.", "ಸರಿ, ನಿಲ್ಲಿಸಿದ್ದೇನೆ. ಏನೂ ಆರ್ಡರ್ ಆಗಿಲ್ಲ.",
                  "సరే, ఆపేశాను. ఏదీ ఆర్డర్ కాలేదు.", "ठीक है, रोक दिया। कुछ ऑर्डर नहीं हुआ।"),
})


def t(key: str, lang: str = "en", **kwargs) -> str:
    variants = T[key]
    template = variants.get(lang) or variants["en"]
    return template.format(**kwargs)


def fmt_qty(qty: float) -> str:
    return str(int(qty)) if float(qty).is_integer() else f"{qty:g}"


def fmt_items(items, cat: Catalog, lang: str = "en") -> str:
    """items: iterable of dicts or objects with item_id, qty, unit."""
    parts = []
    for it in items:
        get = it.get if isinstance(it, dict) else (lambda k, _it=it: getattr(_it, k))
        unit = UNIT_NAMES[get("unit")].get(lang) or UNIT_NAMES[get("unit")]["en"]
        parts.append(f"{fmt_qty(get('qty'))} {unit} {cat.name(get('item_id'), lang)}")
    return ", ".join(parts)


# Prices and variety choice (price sheet). Kannada, Telugu and Hindi: NOT yet reviewed by a native speaker.
T.update({
    "ask_variety": _m("Which {category} would you like? Reply with the number:",
                      "ಯಾವ {category} ಬೇಕು? ಸಂಖ್ಯೆ ಹೇಳಿ:",
                      "ఏ {category} కావాలి? నంబర్ చెప్పండి:",
                      "कौन सा {category} चाहिए? नंबर बताइए:"),
    "variety_again": _m("Please say the number or the name of one of these.",
                        "ದಯವಿಟ್ಟು ಇವುಗಳಲ್ಲಿ ಒಂದರ ಸಂಖ್ಯೆ ಅಥವಾ ಹೆಸರು ಹೇಳಿ.",
                        "దయచేసి వీటిలో ఒకదాని నంబర్ లేదా పేరు చెప్పండి.",
                        "कृपया इनमें से किसी का नंबर या नाम बताइए।"),
    "variety_line": _m("{n}. {name} - Punarkoota price ₹{group} per {per} (shop ₹{shop})",
                       "{n}. {name} - ಪುನರ್‌ಕೂಟ ಬೆಲೆ {per}ಗೆ ₹{group} (ಅಂಗಡಿ ₹{shop})",
                       "{n}. {name} - పునర్‌కూట ధర {per}కు ₹{group} (షాపు ₹{shop})",
                       "{n}. {name} - पुनर्कूट कीमत प्रति {per} ₹{group} (दुकान ₹{shop})"),
    "list_total": _m("Total: ₹{group} at the Punarkoota price (shop ₹{shop}).",
                     "ಒಟ್ಟು: ಪುನರ್‌ಕೂಟ ಬೆಲೆಯಲ್ಲಿ ₹{group} (ಅಂಗಡಿ ₹{shop}).",
                     "మొత్తం: పునర్‌కూట ధరలో ₹{group} (షాపు ₹{shop}).",
                     "कुल: पुनर्कूट कीमत पर ₹{group} (दुकान ₹{shop})।"),
    "bill_title": _m("Your bill (estimate):", "ನಿಮ್ಮ ಬಿಲ್ (ಅಂದಾಜು):", "మీ బిల్లు (అంచనా):", "आपका बिल (अनुमान):"),
    "bill_line": _m("{n}. {name} - {qty}: Punarkoota price ₹{group} (shop ₹{shop})",
                    "{n}. {name} - {qty}: ಪುನರ್‌ಕೂಟ ಬೆಲೆ ₹{group} (ಅಂಗಡಿ ₹{shop})",
                    "{n}. {name} - {qty}: పునర్‌కూట ధర ₹{group} (షాపు ₹{shop})",
                    "{n}. {name} - {qty}: पुनर्कूट कीमत ₹{group} (दुकान ₹{shop})"),
    "bill_total": _m("Total: Punarkoota price ₹{group} (shop ₹{shop}). You save about ₹{saved} ({pct}%).",
                     "ಒಟ್ಟು: ಪುನರ್‌ಕೂಟ ಬೆಲೆ ₹{group} (ಅಂಗಡಿ ₹{shop}). ನೀವು ಸುಮಾರು ₹{saved} ({pct}%) ಉಳಿಸುತ್ತೀರಿ.",
                     "మొత్తం: పునర్‌కూట ధర ₹{group} (షాపు ₹{shop}). మీరు సుమారు ₹{saved} ({pct}%) ఆదా చేస్తారు.",
                     "कुल: पुनर्कूट कीमत ₹{group} (दुकान ₹{shop})। आप लगभग ₹{saved} ({pct}%) बचाते हैं।"),
    "bill_total_nosave": _m("Total: Punarkoota price ₹{group} (shop ₹{shop}).",
                            "ಒಟ್ಟು: ಪುನರ್‌ಕೂಟ ಬೆಲೆ ₹{group} (ಅಂಗಡಿ ₹{shop}).",
                            "మొత్తం: పునర్‌కూట ధర ₹{group} (షాపు ₹{shop}).",
                            "कुल: पुनर्कूट कीमत ₹{group} (दुकान ₹{shop})।"),
    "bill_note": _m("Punarkoota prices are estimates until seller quotes arrive. Delivery is added in the final bill.",
                    "ಪುನರ್‌ಕೂಟ ಬೆಲೆಗಳು ಮಾರಾಟಗಾರರ ಬೆಲೆ ಬರುವವರೆಗೆ ಅಂದಾಜು. ಡೆಲಿವರಿ ಶುಲ್ಕ ಅಂತಿಮ ಬಿಲ್‌ನಲ್ಲಿ ಸೇರುತ್ತದೆ.",
                    "డిస్ట్రిబ్యూటర్ ధరలు వచ్చే వరకు పునర్‌కూట ధరలు అంచనా. డెలివరీ తుది బిల్లులో కలుస్తుంది.",
                    "डिस्ट्रीब्यूटर की कीमतें आने तक पुनर्कूट कीमतें अनुमान हैं। डिलीवरी अंतिम बिल में जुड़ेगी।"),
})


# Refusals (grocery validation). English text is fixed by the product spec; the others are translations (unreviewed).
T.update({
    "not_available": {
        "en": "Sorry, this item is not available in Punarkoota. Please ask for another grocery item.",
        "kn": "ಕ್ಷಮಿಸಿ, ಈ ವಸ್ತು ಪುನರ್‌ಕೂಟದಲ್ಲಿ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಬೇರೆ ದಿನಸಿ ವಸ್ತುವನ್ನು ಕೇಳಿ.",
        "te": "క్షమించండి, ఈ వస్తువు పునర్‌కూటలో అందుబాటులో లేదు. దయచేసి మరో సరుకును అడగండి.",
        "hi": "क्षमा करें, यह वस्तु पुनर्कूट में उपलब्ध नहीं है। कृपया कोई दूसरी किराना वस्तु बताइए।",
        "ta": "மன்னிக்கவும், இந்தப் பொருள் புனர்கூட்டில் கிடைக்காது. தயவுசெய்து வேறு மளிகைப் பொருளைக் கேளுங்கள்.",
    },
    "non_grocery": {
        "en": "Sorry, Punarkoota only takes grocery orders. Please ask for a grocery item to order, such as rice, dal, sugar or oil.",
        "kn": "ಕ್ಷಮಿಸಿ, ಪುನರ್‌ಕೂಟ ದಿನಸಿ ಆರ್ಡರ್‌ಗಳನ್ನು ಮಾತ್ರ ಸ್ವೀಕರಿಸುತ್ತದೆ. ಅಕ್ಕಿ, ಬೇಳೆ, ಸಕ್ಕರೆ ಅಥವಾ ಎಣ್ಣೆಯಂತಹ ದಿನಸಿ ವಸ್ತುವನ್ನು ಕೇಳಿ.",
        "te": "క్షమించండి, పునర్‌కూట సరుకుల ఆర్డర్లు మాత్రమే తీసుకుంటుంది. బియ్యం, పప్పు, చక్కెర లేదా నూనె వంటి సరుకును అడగండి.",
        "hi": "क्षमा करें, पुनर्कूट केवल किराना ऑर्डर लेता है। कृपया चावल, दाल, चीनी या तेल जैसी किराना वस्तु बताइए।",
        "ta": "மன்னிக்கவும், புனர்கூட் மளிகைப் பொருள் ஆர்டர்களை மட்டுமே ஏற்கும். அரிசி, பருப்பு, சர்க்கரை அல்லது எண்ணெய் போன்ற மளிகைப் பொருளைக் கேளுங்கள்.",
    },
})

# Tamil for every other reply (NOT yet reviewed by a native speaker).
UNIT_NAMES["kg"]["ta"] = "கிலோ"; UNIT_NAMES["g"]["ta"] = "கிராம்"; UNIT_NAMES["litre"]["ta"] = "லிட்டர்"
UNIT_NAMES["packet"]["ta"] = "பாக்கெட்"; UNIT_NAMES["ml"]["ta"] = "மி.லி"; UNIT_NAMES["piece"]["ta"] = "துண்டு"
_TA = {
    "greeting": "வணக்கம்! நான் புனர்கூட். உங்களுக்கு என்ன வேண்டும் என்று சொல்லுங்கள், எ.கா: ஐந்து கிலோ அரிசி.",
    "chitchat": "நான் புனர்கூட், உங்கள் ஊர் மக்கள் சேர்ந்து குறைந்த விலையில் மளிகை வாங்க உதவும் AI உதவியாளர். உங்களுக்கு என்ன வேண்டும் என்று சொல்லுங்கள்.",
    "confirm": "உங்கள் ஆர்டர்: {items}. சரியா? ஆம் என்றால் 1, இல்லை என்றால் 2 அனுப்புங்கள்.",
    "confirmed": "முடிந்தது! உங்கள் ஆர்டர் ஊர் கூடையில் சேர்க்கப்பட்டது. இதுவரை {households} வீடுகள் சேர்ந்துள்ளன.",
    "rejected": "சரி, ரத்து செய்யப்பட்டது. மீண்டும் சொல்லுங்கள்.",
    "ask_qty": "{item} எவ்வளவு வேண்டும்?",
    "unsupported": "மன்னிக்கவும், அதை இன்னும் ஆர்டர் செய்ய முடியாது.",
    "unclear": "மன்னிக்கவும், புரியவில்லை. மீண்டும் சொல்லுங்கள், எ.கா: ஐந்து கிலோ அரிசி.",
    "bill": "உங்கள் பில் ₹{pay}. உள்ளூர் கடை விலை ₹{local}. நீங்கள் ₹{saved} சேமித்தீர்கள்!",
    "ask_order": "உங்கள் மளிகை ஆர்டரைச் சொல்லுங்கள், எ.கா: 2 கிலோ அரிசி மற்றும் 1 லிட்டர் பால்.",
    "no_items": "மளிகைப் பொருள் எதுவும் கிடைக்கவில்லை. உங்களுக்கு என்ன வேண்டும் என்று சொல்லுங்கள், எ.கா: 2 கிலோ அரிசி.",
    "list_title": "உங்கள் மளிகைப் பட்டியல்:",
    "confirm_menu": "ஆர்டரை உறுதிசெய்ய 1, பட்டியலை மீண்டும் கேட்க 2, மாற்ற 3, பில் பார்க்க 4 சொல்லுங்கள்.",
    "change_menu": "என்ன செய்யலாம்? 1 = பொருள் சேர்க்க/மாற்ற, 2 = பொருள் நீக்க, 3 = மீண்டும் தொடங்க, 4 = பட்டியலுக்குத் திரும்ப.",
    "ask_add": "எதைச் சேர்க்க அல்லது மாற்ற வேண்டும் என்று சொல்லுங்கள், எ.கா: 3 கிலோ சர்க்கரை.",
    "ask_remove": "எந்தப் பொருளை நீக்க வேண்டும்?",
    "removed_items": "நீக்கப்பட்டது: {items}.",
    "remove_none": "அந்தப் பொருள் உங்கள் பட்டியலில் இல்லை.",
    "list_empty": "உங்கள் பட்டியல் இப்போது காலியாக உள்ளது.",
    "pick_again": "தயவுசெய்து {options} சொல்லுங்கள்.",
    "order_done": "உங்கள் ஆர்டர் உறுதிசெய்யப்பட்டது. நன்றி!",
    "stopped": "சரி, நிறுத்திவிட்டேன். எதுவும் ஆர்டர் ஆகவில்லை.",
    "ask_variety": "எந்த {category} வேண்டும்? எண்ணைச் சொல்லுங்கள்:",
    "variety_again": "தயவுசெய்து இவற்றில் ஒன்றின் எண் அல்லது பெயரைச் சொல்லுங்கள்.",
    "variety_line": "{n}. {name} - புனர்கூட்டு விலை {per}க்கு ₹{group} (கடை ₹{shop})",
    "list_total": "மொத்தம்: புனர்கூட்டு விலையில் ₹{group} (கடை ₹{shop}).",
    "bill_title": "உங்கள் பில் (மதிப்பீடு):",
    "bill_line": "{n}. {name} - {qty}: புனர்கூட்டு விலை ₹{group} (கடை ₹{shop})",
    "bill_total": "மொத்தம்: புனர்கூட்டு விலை ₹{group} (கடை ₹{shop}). நீங்கள் சுமார் ₹{saved} ({pct}%) சேமிக்கிறீர்கள்.",
    "bill_total_nosave": "மொத்தம்: புனர்கூட்டு விலை ₹{group} (கடை ₹{shop}).",
    "bill_note": "விற்பனையாளர் விலை வரும் வரை புனர்கூட்டு விலைகள் மதிப்பீடே. டெலிவரி கட்டணம் இறுதி பில்லில் சேரும்.",
}
for _k, _v in _TA.items():
    T[_k]["ta"] = _v


# Basket editing and payment choice in the chat (Kannada, Telugu, Hindi, Tamil NOT yet reviewed by a native speaker).
def _m5(en, kn, te, hi, ta):
    return {"en": en, "kn": kn, "te": te, "hi": hi, "ta": ta}


T.update({
    "pay_menu": _m5("How would you like to pay? Reply 1 for Cash on Delivery, 2 for UPI.",
                    "ಪಾವತಿ ಹೇಗೆ ಮಾಡುತ್ತೀರಿ? ಡೆಲಿವರಿ ಸಮಯದಲ್ಲಿ ನಗದಿಗೆ 1, UPI ಗೆ 2 ಹೇಳಿ.",
                    "చెల్లింపు ఎలా చేస్తారు? డెలివరీ సమయంలో నగదుకు 1, UPI కు 2 చెప్పండి.",
                    "भुगतान कैसे करेंगे? डिलीवरी पर नकद के लिए 1, UPI के लिए 2 बोलिए।",
                    "எப்படி பணம் செலுத்துவீர்கள்? டெலிவரியில் பணம் என்றால் 1, UPI என்றால் 2 சொல்லுங்கள்."),
    "pay_upi_off": _m5("UPI payment is not available right now. Please choose Cash on Delivery (reply 1).",
                       "UPI ಪಾವತಿ ಈಗ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ನಗದು (1) ಆಯ್ಕೆಮಾಡಿ.",
                       "UPI చెల్లింపు ఇప్పుడు అందుబాటులో లేదు. దయచేసి నగదు (1) ఎంచుకోండి.",
                       "UPI भुगतान अभी उपलब्ध नहीं है। कृपया नकद (1) चुनें।",
                       "UPI கட்டணம் இப்போது கிடைக்கவில்லை. தயவுசெய்து பணம் (1) தேர்ந்தெடுக்கவும்."),
    "order_placed_cod": _m5("Your order is placed. Pay cash on delivery. Thank you!",
                            "ನಿಮ್ಮ ಆರ್ಡರ್ ಆಗಿದೆ. ಡೆಲಿವರಿ ಸಮಯದಲ್ಲಿ ನಗದು ಕೊಡಿ. ಧನ್ಯವಾದಗಳು!",
                            "మీ ఆర్డర్ చేయబడింది. డెలివరీ సమయంలో నగదు ఇవ్వండి. ధన్యవాదాలు!",
                            "आपका ऑर्डर हो गया। डिलीवरी पर नकद दें। धन्यवाद!",
                            "உங்கள் ஆர்டர் செய்யப்பட்டது. டெலிவரியில் பணம் கொடுக்கவும். நன்றி!"),
    "order_placed_upi": _m5("Your order is placed. You will pay by UPI from My Orders once the final bill is ready.",
                            "ನಿಮ್ಮ ಆರ್ಡರ್ ಆಗಿದೆ. ಅಂತಿಮ ಬಿಲ್ ಸಿದ್ಧವಾದ ಮೇಲೆ 'ನನ್ನ ಆರ್ಡರ್‌ಗಳು' ನಲ್ಲಿ UPI ಮೂಲಕ ಪಾವತಿಸಿ.",
                            "మీ ఆర్డర్ చేయబడింది. తుది బిల్లు సిద్ధమయ్యాక 'నా ఆర్డర్లు' లో UPI ద్వారా చెల్లించండి.",
                            "आपका ऑर्डर हो गया। अंतिम बिल तैयार होने पर 'मेरे ऑर्डर' में UPI से भुगतान करें।",
                            "உங்கள் ஆர்டர் செய்யப்பட்டது. இறுதி பில் தயாரானதும் 'என் ஆர்டர்கள்' பகுதியில் UPI மூலம் செலுத்துங்கள்."),
    "basket_empty": _m5("Your basket is empty. Tell me what you need, for example: 2 kg rice.",
                        "ನಿಮ್ಮ ಬುಟ್ಟಿ ಖಾಲಿ ಇದೆ. ನಿಮಗೆ ಬೇಕಾದದ್ದು ಹೇಳಿ, ಉದಾಹರಣೆ: 2 ಕೆಜಿ ಅಕ್ಕಿ.",
                        "మీ బుట్ట ఖాళీగా ఉంది. మీకు కావలసినది చెప్పండి, ఉదాహరణ: 2 కిలోల బియ్యం.",
                        "आपकी टोकरी खाली है। बताइए क्या चाहिए, जैसे: 2 किलो चावल।",
                        "உங்கள் கூடை காலியாக உள்ளது. என்ன வேண்டும் என்று சொல்லுங்கள், எ.கா: 2 கிலோ அரிசி."),
    "basket_cleared": _m5("Basket cleared.", "ಬುಟ್ಟಿ ಖಾಲಿ ಮಾಡಿದೆ.", "బుట్ట ఖాళీ చేశాను.", "टोकरी खाली कर दी।", "கூடை காலியாக்கப்பட்டது."),
    "qty_changed": _m5("Updated: {name} is now {qty}.", "ಬದಲಾಯಿಸಿದೆ: {name} ಈಗ {qty}.",
                       "మార్చాను: {name} ఇప్పుడు {qty}.", "बदल दिया: {name} अब {qty}।", "மாற்றப்பட்டது: {name} இப்போது {qty}."),
    "added_note": _m5("Added: {items}.", "ಸೇರಿಸಿದೆ: {items}.", "చేర్చాను: {items}.", "जोड़ दिया: {items}।", "சேர்க்கப்பட்டது: {items}."),
    "which_one": _m5("Which one do you mean: {names}? Please say the full name.",
                     "ಯಾವುದು: {names}? ಪೂರ್ಣ ಹೆಸರು ಹೇಳಿ.", "ఏది: {names}? పూర్తి పేరు చెప్పండి.",
                     "कौन सा: {names}? पूरा नाम बताइए।", "எது: {names}? முழு பெயரைச் சொல்லுங்கள்."),
    "not_in_basket": _m5("That item is not in your basket.", "ಆ ವಸ್ತು ನಿಮ್ಮ ಬುಟ್ಟಿಯಲ್ಲಿ ಇಲ್ಲ.",
                         "ఆ వస్తువు మీ బుట్టలో లేదు.", "वह वस्तु आपकी टोकरी में नहीं है।", "அந்தப் பொருள் உங்கள் கூடையில் இல்லை."),
    "also_note": _m5("(I could not add some items. ", "(ಕೆಲವು ವಸ್ತುಗಳನ್ನು ಸೇರಿಸಲಾಗಲಿಲ್ಲ. ", "(కొన్ని వస్తువులను చేర్చలేకపోయాను. ",
                     "(कुछ वस्तुएँ नहीं जोड़ पाया। ", "(சில பொருட்களைச் சேர்க்க முடியவில்லை. "),
})
