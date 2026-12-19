"""Word lists used to tell apart (a) groceries we do not stock and (b) things that are not groceries at all.

Anything that matches a catalogue item is handled elsewhere; these lists only decide which refusal to give.
Kannada, Telugu, Hindi and Tamil spellings here are NOT yet reviewed by a native speaker.
"""
from __future__ import annotations

from .catalog import Catalog

NOT_AVAILABLE_EN = ("Sorry, this item is currently not available in our grocery list. "
                    "Please try another available grocery item.")
NON_GROCERY_EN = "Sorry! Punarkutta currently accepts only grocery orders. Please ask me about grocery items."

UNAVAILABLE = """
milk curd yogurt butter cheese paneer egg eggs bread ghee ragi maida rava sooji semolina coconut banana apple orange
mango grapes biscuit biscuits chips chocolate soap shampoo toothpaste detergent coriander ginger garlic chilli
turmeric cumin mustard pepper cardamom cashew almond groundnut peanut urad rajma peas poha corn noodles pasta
chicken fish mutton meat cabbage cauliflower beans spinach lemon cucumber
onion onions tomato tomatoes potato potatoes brinjal eggplant carrot carrots capsicum okra pumpkin radish beetroot
ಈರುಳ್ಳಿ ಟೊಮೆಟೊ ಆಲೂಗಡ್ಡೆ ಬದನೆಕಾಯಿ ಕ್ಯಾರೆಟ್ ಬೆಂಡೆಕಾಯಿ ఉల్లిపాయ ఉల్లిపాయలు టమోటా టమాటా బంగాళదుంప బంగాళాదుంప వంకాయ క్యారెట్ బెండకాయ
प्याज टमाटर आलू बैंगन गाजर भिंडी वेंगायम தக்காளி வெங்காயம் உருளைக்கிழங்கு கத்திரிக்காய் கத்தரிக்காய் கேரட் வெண்டைக்காய்
vengayam thakkali urulaikizhangu kathirikai ullipaya tamata kyaarat eerulli aloo pyaaz tamatar baingan gajar
P: coconut oil|groundnut oil|palm oil|olive oil|mustard oil|काली मिर्च
haalu halu mosaru tuppa benne mottey motte raagi ಹಾಲು ಮೊಸರು ಬೆಣ್ಣೆ ತುಪ್ಪ ಮೊಟ್ಟೆ ಬ್ರೆಡ್ ರಾಗಿ ಮೈದಾ ರವೆ ತೆಂಗಿನಕಾಯಿ
ಬಾಳೆಹಣ್ಣು ಸೇಬು ಬೆಳ್ಳುಳ್ಳಿ ಶುಂಠಿ ಅರಿಶಿನ ಜೀರಿಗೆ ಸಾಸಿವೆ ಕಾಳುಮೆಣಸು ನಿಂಬೆಹಣ್ಣು ಎಲೆಕೋಸು ಹೂಕೋಸು ಬೀನ್ಸ್ ಸಾಬೂನು ಬಿಸ್ಕತ್ತು
paalu palu perugu venna neyyi gudlu పాలు పెరుగు వెన్న నెయ్యి గుడ్డు గుడ్లు బ్రెడ్ రాగులు మైదా రవ్వ కొబ్బరి అరటిపండు ఆపిల్
వెల్లుల్లి అల్లం పసుపు జీలకర్ర ఆవాలు మిరియాలు నిమ్మకాయ క్యాబేజీ సబ్బు
doodh dahi makhan anda nariyal kela seb lahsun adrak haldi jeera दूध दही मक्खन घी अंडा अंडे ब्रेड रागी मैदा सूजी रवा नारियल केला सेब
लहसुन अदरक हल्दी जीरा सरसों नींबू साबुन पनीर
paal thayir nei muttai thengai poondu inji பால் தயிர் வெண்ணெய் நெய் முட்டை ரொட்டி ராகி மைதா ரவை தேங்காய் வாழைப்பழம் ஆப்பிள்
பூண்டு இஞ்சி மஞ்சள் சீரகம் கடுகு மிளகு எலுமிச்சை முட்டைக்கோஸ் சோப்பு
"""
NON_GROCERY = """
fridge refrigerator tv television mobile phone smartphone laptop computer furniture sofa chair bed mattress cupboard
almirah fan cooler ac microwave heater geyser bike motorcycle scooter car bicycle cycle truck tractor charger
headphones speaker camera watch shoes clothes saree shirt jewellery
P: washing machine|air conditioner|mixer grinder|water heater|gas stove
ಫ್ರಿಜ್ ರೆಫ್ರಿಜರೇಟರ್ ಟಿವಿ ಮೊಬೈಲ್ ಫೋನ್ ಸೋಫಾ ಕುರ್ಚಿ ಮಂಚ ಬೈಕ್ ಕಾರು ಸೈಕಲ್ ಫ್ಯಾನ್ ಟ್ರ್ಯಾಕ್ಟರ್ ಪೀಠೋಪಕರಣ ಲ್ಯಾಪ್‌ಟಾಪ್
P: ವಾಷಿಂಗ್ ಮಷಿನ್
ఫ్రిజ్ రిఫ్రిజిరేటర్ టీవీ మొబైల్ ఫోన్ సోఫా కుర్చీ మంచం బైక్ కారు సైకిల్ ఫ్యాన్ ట్రాక్టర్ ఫర్నిచర్ ల్యాప్‌టాప్
P: వాషింగ్ మెషిన్
फ्रिज रेफ्रिजरेटर टीवी मोबाइल फोन सोफा कुर्सी पलंग बाइक कार साइकिल पंखा ट्रैक्टर फर्नीचर लैपटॉप
P: वाशिंग मशीन
ஃப்ரிஜ் ஃபிரிட்ஜ் டிவி தொலைக்காட்சி மொபைல் போன் லேப்டாப் சோபா நாற்காலி கட்டில் பைக் கார் சைக்கிள் மின்விசிறி டிராக்டர் மரச்சாமான்
P: குளிர்சாதனப் பெட்டி|வாஷிங் மெஷின்
"""


def _entries(blob: str) -> set[tuple]:
    out = set()
    for line in blob.splitlines():
        line = line.strip()
        parts = line[2:].split("|") if line.startswith("P:") else line.split()
        for p in parts:
            tok = tuple(Catalog.tokenize(p))
            if tok:
                out.add(tok)
    return out


_UNAVAILABLE = _entries(UNAVAILABLE)
_NON_GROCERY = _entries(NON_GROCERY)
_MAXLEN = max(len(e) for e in _UNAVAILABLE | _NON_GROCERY)


def classify_tokens(tokens: list[str], skip: set[int] | None = None) -> list[tuple[str, str]]:
    """Return [(kind, word)] for tokens outside `skip` (positions already matched to catalogue items).
    kind is 'non_grocery' or 'unavailable'."""
    skip = skip or set()
    found, i = [], 0
    while i < len(tokens):
        hit = None
        for n in range(min(_MAXLEN, len(tokens) - i), 0, -1):
            if any(j in skip for j in range(i, i + n)):
                continue
            key = tuple(tokens[i:i + n])
            if key in _NON_GROCERY:
                hit = ("non_grocery", " ".join(key), n)
                break
            if key in _UNAVAILABLE:
                hit = ("unavailable", " ".join(key), n)
                break
        if hit:
            found.append(hit[:2])
            i += hit[2]
        else:
            i += 1
    return found


def all_words() -> set[str]:
    """Words in the refusal lists: never 'corrected' into a catalogue item."""
    return {t for e in _UNAVAILABLE | _NON_GROCERY for t in e}
