/* PunarKoota villager app: sign in -> chat list -> conversation with the grocery bot (text or voice) -> orders -> profile. */
(() => {
const { esc, get, post, put, toast, ICON, fmtTime, rs } = PK;
const root = document.getElementById("root");
const LANGS = { en: "English", kn: "ಕನ್ನಡ", te: "తెలుగు", hi: "हिन्दी", ta: "தமிழ்" };
const SPEECH = { en: "en-IN", kn: "kn-IN", te: "te-IN", hi: "hi-IN", ta: "ta-IN" };
// Interface words. Kannada, Telugu and Hindi are NOT yet reviewed by a native speaker.
const I18N = {
  en: { signin: "Welcome", tagline: "One village, shared pocket. Order groceries by chat or voice.", name: "Your name", phone: "Mobile number", village: "Village", language: "Language",
    cont: "Continue", staff: "Staff or seller? Open the portal", chats: "Chats", orders: "My orders", profile: "Profile", search: "Search", assistant: "PunarKoota Assistant",
    online: "online", type: "Type your order…", listening: "Listening…", tapsend: "Tap to send", cancel: "Cancel", confirm: "Confirm order", again: "Hear the list again", change: "Change order",
    bill: "See bill", add: "Add items", remove: "Remove items", restart: "Start again", back: "Back to list", stop: "Cancel order", theme: "Light / dark theme", logout: "Log out",
    basketTile: "Village basket", basketHint: "Your orders, savings and bills", noOrders: "You have no confirmed orders yet.", estTotal: "Estimated total (Punarkoota price)", estSave: "Estimated saving",
    households: "households in the basket", status: "Basket status", bills: "Your bills", paychoice: "How will you pay?", upi: "UPI (simulated)", cash: "Cash", upinote: "UPI is simulated in this prototype. Pay the delivery partner; they record it.",
    paid: "Paid", unpaid: "Not paid yet", delivery: "Delivery", total: "Punarkoota total", shop: "Shop price", save: "You save", confirmed: "Order confirmed", noMic: "Microphone is not available. Allow it in the browser, or type your order.",
    heard: "I heard", nothing: "I could not hear anything. Please try again.", speak: "Speak", yourName: "Name", send: "Send", example: ["2 kg rice", "1 kg sugar and 250 g tea", "500 ml sunflower oil"], examples: "Try saying" },
  kn: { signin: "ಸ್ವಾಗತ", tagline: "ಒಂದು ಹಳ್ಳಿ, ಹಂಚಿಕೆಯ ಜೇಬು. ಚಾಟ್ ಅಥವಾ ಧ್ವನಿಯಲ್ಲಿ ದಿನಸಿ ಆರ್ಡರ್ ಮಾಡಿ.", name: "ನಿಮ್ಮ ಹೆಸರು", phone: "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ", village: "ಹಳ್ಳಿ", language: "ಭಾಷೆ",
    cont: "ಮುಂದುವರಿಸಿ", staff: "ಸಿಬ್ಬಂದಿ ಅಥವಾ ಮಾರಾಟಗಾರರೇ? ಪೋರ್ಟಲ್ ತೆರೆಯಿರಿ", chats: "ಚಾಟ್‌ಗಳು", orders: "ನನ್ನ ಆರ್ಡರ್‌ಗಳು", profile: "ಪ್ರೊಫೈಲ್", search: "ಹುಡುಕಿ", assistant: "ಪುನರ್‌ಕೂಟ ಸಹಾಯಕ",
    online: "ಆನ್‌ಲೈನ್", type: "ನಿಮ್ಮ ಆರ್ಡರ್ ಟೈಪ್ ಮಾಡಿ…", listening: "ಕೇಳುತ್ತಿದ್ದೇನೆ…", tapsend: "ಕಳುಹಿಸಲು ಒತ್ತಿ", cancel: "ರದ್ದು", confirm: "ಆರ್ಡರ್ ಖಚಿತಪಡಿಸಿ", again: "ಪಟ್ಟಿ ಮತ್ತೆ ಕೇಳಿ", change: "ಬದಲಿಸಿ",
    bill: "ಬಿಲ್ ನೋಡಿ", add: "ಸೇರಿಸಿ", remove: "ತೆಗೆಯಿರಿ", restart: "ಮತ್ತೆ ಶುರು", back: "ಪಟ್ಟಿಗೆ ಹಿಂದೆ", stop: "ಆರ್ಡರ್ ರದ್ದು", theme: "ಬೆಳಕು / ಕತ್ತಲೆ", logout: "ಲಾಗ್ ಔಟ್",
    basketTile: "ಹಳ್ಳಿಯ ಬುಟ್ಟಿ", basketHint: "ನಿಮ್ಮ ಆರ್ಡರ್, ಉಳಿತಾಯ, ಬಿಲ್", noOrders: "ಇನ್ನೂ ಖಚಿತ ಆರ್ಡರ್ ಇಲ್ಲ.", estTotal: "ಅಂದಾಜು ಒಟ್ಟು (ಪುನರ್‌ಕೂಟ ಬೆಲೆ)", estSave: "ಅಂದಾಜು ಉಳಿತಾಯ",
    households: "ಮನೆಗಳು ಬುಟ್ಟಿಯಲ್ಲಿ", status: "ಬುಟ್ಟಿಯ ಸ್ಥಿತಿ", bills: "ನಿಮ್ಮ ಬಿಲ್‌ಗಳು", paychoice: "ಹೇಗೆ ಪಾವತಿಸುತ್ತೀರಿ?", upi: "UPI (ಅನುಕರಣೆ)", cash: "ನಗದು", upinote: "ಈ ಮಾದರಿಯಲ್ಲಿ UPI ಅನುಕರಣೆ ಮಾತ್ರ. ಡೆಲಿವರಿ ಪಾಲುದಾರರಿಗೆ ಪಾವತಿಸಿ.",
    paid: "ಪಾವತಿಯಾಗಿದೆ", unpaid: "ಇನ್ನೂ ಪಾವತಿಯಾಗಿಲ್ಲ", delivery: "ವಿತರಣೆ", total: "ಗುಂಪು ಒಟ್ಟು", shop: "ಅಂಗಡಿ ಬೆಲೆ", save: "ಉಳಿತಾಯ", confirmed: "ಆರ್ಡರ್ ಖಚಿತವಾಗಿದೆ", noMic: "ಮೈಕ್ರೋಫೋನ್ ಲಭ್ಯವಿಲ್ಲ. ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಅನುಮತಿಸಿ ಅಥವಾ ಟೈಪ್ ಮಾಡಿ.",
    heard: "ನಾನು ಕೇಳಿದ್ದು", nothing: "ಏನೂ ಕೇಳಿಸಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.", speak: "ಮಾತನಾಡಿ", yourName: "ಹೆಸರು", send: "ಕಳುಹಿಸಿ", example: ["2 ಕೆಜಿ ಅಕ್ಕಿ", "1 ಕೆಜಿ ಸಕ್ಕರೆ", "250 ಗ್ರಾಂ ಚಹಾ"], examples: "ಹೀಗೆ ಹೇಳಿ" },
  te: { signin: "స్వాగతం", tagline: "ఒక ఊరు, ఉమ్మడి జేబు. చాట్ లేదా వాయిస్‌తో సరుకులు ఆర్డర్ చేయండి.", name: "మీ పేరు", phone: "మొబైల్ నంబర్", village: "ఊరు", language: "భాష",
    cont: "కొనసాగించండి", staff: "సిబ్బంది లేదా పంపిణీదారా? పోర్టల్ తెరవండి", chats: "చాట్‌లు", orders: "నా ఆర్డర్లు", profile: "ప్రొఫైల్", search: "వెతకండి", assistant: "పునర్‌కూట సహాయకుడు",
    online: "ఆన్‌లైన్", type: "మీ ఆర్డర్ టైప్ చేయండి…", listening: "వింటున్నాను…", tapsend: "పంపడానికి నొక్కండి", cancel: "రద్దు", confirm: "ఆర్డర్ నిర్ధారించండి", again: "జాబితా మళ్లీ వినండి", change: "మార్చండి",
    bill: "బిల్లు చూడండి", add: "చేర్చండి", remove: "తీసివేయండి", restart: "మళ్లీ మొదలు", back: "జాబితాకు వెనక్కి", stop: "ఆర్డర్ రద్దు", theme: "లైట్ / డార్క్", logout: "లాగ్ అవుట్",
    basketTile: "ఊరి బుట్ట", basketHint: "మీ ఆర్డర్లు, ఆదా, బిల్లులు", noOrders: "ఇంకా నిర్ధారిత ఆర్డర్లు లేవు.", estTotal: "అంచనా మొత్తం (పునర్‌కూట ధర)", estSave: "అంచనా ఆదా",
    households: "ఇళ్లు బుట్టలో", status: "బుట్ట స్థితి", bills: "మీ బిల్లులు", paychoice: "ఎలా చెల్లిస్తారు?", upi: "UPI (అనుకరణ)", cash: "నగదు", upinote: "ఈ నమూనాలో UPI అనుకరణ మాత్రమే. డెలివరీ భాగస్వామి‌కు చెల్లించండి.",
    paid: "చెల్లించారు", unpaid: "ఇంకా చెల్లించలేదు", delivery: "డెలివరీ", total: "గ్రూప్ మొత్తం", shop: "షాపు ధర", save: "ఆదా", confirmed: "ఆర్డర్ నిర్ధారితమైంది", noMic: "మైక్రోఫోన్ అందుబాటులో లేదు. బ్రౌజర్‌లో అనుమతించండి లేదా టైప్ చేయండి.",
    heard: "నేను విన్నది", nothing: "ఏమీ వినిపించలేదు. మళ్లీ ప్రయత్నించండి.", speak: "మాట్లాడండి", yourName: "పేరు", send: "పంపండి", example: ["2 కిలోల బియ్యం", "1 కిలో చక్కెర", "250 గ్రాముల టీ"], examples: "ఇలా చెప్పండి" },
  hi: { signin: "स्वागत है", tagline: "एक गाँव, साझा जेब। चैट या आवाज़ से राशन ऑर्डर करें।", name: "आपका नाम", phone: "मोबाइल नंबर", village: "गाँव", language: "भाषा",
    cont: "आगे बढ़ें", staff: "स्टाफ या विक्रेता? पोर्टल खोलें", chats: "चैट", orders: "मेरे ऑर्डर", profile: "प्रोफ़ाइल", search: "खोजें", assistant: "पुनर्कूट सहायक",
    online: "ऑनलाइन", type: "अपना ऑर्डर लिखें…", listening: "सुन रहा हूँ…", tapsend: "भेजने के लिए दबाएँ", cancel: "रद्द", confirm: "ऑर्डर पक्का करें", again: "सूची फिर सुनें", change: "बदलें",
    bill: "बिल देखें", add: "जोड़ें", remove: "हटाएँ", restart: "फिर से शुरू", back: "सूची पर वापस", stop: "ऑर्डर रद्द", theme: "लाइट / डार्क", logout: "लॉग आउट",
    basketTile: "गाँव की टोकरी", basketHint: "आपके ऑर्डर, बचत और बिल", noOrders: "अभी कोई पक्का ऑर्डर नहीं है।", estTotal: "अनुमानित कुल (पुनर्कूट कीमत)", estSave: "अनुमानित बचत",
    households: "घर टोकरी में", status: "टोकरी की स्थिति", bills: "आपके बिल", paychoice: "भुगतान कैसे करेंगे?", upi: "UPI (नकली)", cash: "नकद", upinote: "इस प्रोटोटाइप में UPI केवल नकली है। डिलीवरी पार्टनर को भुगतान करें।",
    paid: "भुगतान हो गया", unpaid: "अभी भुगतान नहीं", delivery: "डिलीवरी", total: "ग्रुप कुल", shop: "दुकान की कीमत", save: "बचत", confirmed: "ऑर्डर पक्का हुआ", noMic: "माइक्रोफ़ोन उपलब्ध नहीं। ब्राउज़र में अनुमति दें या टाइप करें।",
    heard: "मैंने सुना", nothing: "कुछ सुनाई नहीं दिया। फिर कोशिश करें।", speak: "बोलें", yourName: "नाम", send: "भेजें", example: ["2 किलो चावल", "1 किलो चीनी", "250 ग्राम चाय"], examples: "ऐसे बोलें" },
};

// Newer interface words. Missing translations fall back to English. Kannada, Telugu, Hindi and Tamil are NOT yet reviewed by a native speaker.
Object.assign(I18N.en, { qrScan: "Scan this QR with any UPI app (GPay, PhonePe, Paytm)", qrAmount: "Amount to pay", qrEstimate: "estimate, final bill comes after approval", qrRef: "UPI reference number (UTR)", qrRefHint: "12 digit number from your app", qrNote: "Your payment is checked by the team against the bank record. The order is marked paid only after that.", qrPaid: "I have paid", qrSaved: "Saved. We will check your payment.", voiceOn: "Voice replies on", voiceOff: "Voice replies off", deliveryLoc: "Delivery location", address: "Address / landmark", addrHint: "House, street, landmark", useMyLoc: "Use my current location", saveLoc: "Save location", noLoc: "No map location saved yet",
  saved: "Saved", history: "Order history", details: "Details", track: "Track", reorder: "Reorder", payUpi: "Pay by UPI", cancelOrder: "Cancel order", cancelAsk: "Cancel this order?", cancelled: "Cancelled", reordered: "Items loaded. Review and place the order.",
  estimate: "estimate", payment: "Payment", collector: "Delivery Partner", back2: "Back", eta: "ETA", straight: "straight-line", noDest: "Save your delivery location to see the route.", waitGps: "Waiting for the collector's location…", liveLater: "Live tracking starts when the order is out for delivery.",
  deliveredMsg: "Delivered. Thank you!", upiOff: "UPI payment is not available right now.", paySuccess: "Payment received", payPending: "Payment is pending. It will update soon.", payFailed: "Payment failed. Nothing was marked paid.", payCancelled: "Payment window closed.",
  cod: "Cash on Delivery", upiBtn: "UPI", clearBasket: "Clear basket", placeOrder: "Place order", plus: "More", minus: "Less", del: "Remove" });
I18N.ta = { signin: "வரவேற்பு", tagline: "ஒரு கிராமம், பகிர்ந்த பை. அரட்டை அல்லது குரலில் மளிகை ஆர்டர் செய்யுங்கள்.", name: "உங்கள் பெயர்", phone: "மொபைல் எண்", village: "கிராமம்", language: "மொழி", cont: "தொடரவும்",
  staff: "ஊழியரா? போர்ட்டலைத் திறக்கவும்", chats: "அரட்டைகள்", orders: "என் ஆர்டர்கள்", profile: "சுயவிவரம்", search: "தேடு", assistant: "புனர்கூட் உதவியாளர்", online: "ஆன்லைன்", type: "உங்கள் ஆர்டரை தட்டச்சு செய்யுங்கள்…",
  listening: "கேட்கிறேன்…", tapsend: "அனுப்ப தட்டவும்", cancel: "ரத்து", confirm: "ஆர்டரை உறுதிசெய்", again: "பட்டியலை மீண்டும் கேள்", change: "மாற்று", bill: "பில் பார்", add: "சேர்", remove: "நீக்கு", restart: "மீண்டும் தொடங்கு", back: "பட்டியலுக்கு",
  stop: "ஆர்டரை ரத்து செய்", theme: "ஒளி / இருள் தீம்", logout: "வெளியேறு", basketTile: "கிராமக் கூடை", basketHint: "உங்கள் ஆர்டர்கள், சேமிப்பு, பில்கள்", noOrders: "இன்னும் ஆர்டர்கள் இல்லை.", households: "வீடுகள் கூடையில்", status: "கூடை நிலை",
  total: "மொத்தம்", shop: "கடை விலை", save: "நீங்கள் சேமிப்பது", confirmed: "ஆர்டர் உறுதியானது", heard: "நான் கேட்டது", speak: "பேசுங்கள்", send: "அனுப்பு", examples: "இப்படிச் சொல்லுங்கள்", example: ["2 கிலோ அரிசி", "1 கிலோ சர்க்கரை, 250 கிராம் தேயிலைத் தூள்"],
  deliveryLoc: "டெலிவரி இடம்", address: "முகவரி / அடையாளம்", useMyLoc: "என் இடத்தைப் பயன்படுத்து", saveLoc: "இடத்தைச் சேமி", history: "ஆர்டர் வரலாறு", details: "விவரங்கள்", track: "கண்காணி", reorder: "மீண்டும் ஆர்டர்", payUpi: "UPI மூலம் செலுத்து",
  cancelOrder: "ஆர்டரை ரத்து செய்", payment: "கட்டணம்", collector: "டெலிவரி பார்ட்னர்", cod: "டெலிவரியில் பணம்", upiBtn: "UPI", clearBasket: "கூடையை காலியாக்கு", placeOrder: "ஆர்டர் செய்", del: "நீக்கு", estimate: "மதிப்பீடு" };

// Button and label words for the newer screens (order card, payment, orders tab) in every language.
Object.assign(I18N.kn, { qrScan: "ಯಾವುದೇ UPI ಆ್ಯಪ್\u200cನಿಂದ (GPay, PhonePe, Paytm) ಈ QR ಸ್ಕ್ಯಾನ್ ಮಾಡಿ", qrAmount: "ಪಾವತಿಸಬೇಕಾದ ಮೊತ್ತ", qrEstimate: "ಅಂದಾಜು, ಅಂತಿಮ ಬಿಲ್ ಅನುಮೋದನೆಯ ನಂತರ", qrRef: "UPI ರೆಫರೆನ್ಸ್ ಸಂಖ್ಯೆ (UTR)", qrRefHint: "ಆ್ಯಪ್\u200cನಲ್ಲಿರುವ 12 ಅಂಕಿಗಳ ಸಂಖ್ಯೆ", qrNote: "ತಂಡವು ಬ್ಯಾಂಕ್ ದಾಖಲೆಯೊಂದಿಗೆ ನಿಮ್ಮ ಪಾವತಿಯನ್ನು ಪರಿಶೀಲಿಸುತ್ತದೆ. ಅದರ ನಂತರವೇ ಆರ್ಡರ್ ಪಾವತಿಸಿದೆ ಎಂದು ಗುರುತಾಗುತ್ತದೆ.", qrPaid: "ನಾನು ಪಾವತಿಸಿದ್ದೇನೆ", qrSaved: "ಉಳಿಸಲಾಗಿದೆ. ನಾವು ನಿಮ್ಮ ಪಾವತಿ ಪರಿಶೀಲಿಸುತ್ತೇವೆ.", voiceOn: "ಧ್ವನಿ ಉತ್ತರ ಆನ್", voiceOff: "ಧ್ವನಿ ಉತ್ತರ ಆಫ್", deliveryLoc: "ಡೆಲಿವರಿ ಸ್ಥಳ", address: "ವಿಳಾಸ / ಗುರುತು", addrHint: "ಮನೆ, ರಸ್ತೆ, ಗುರುತು", useMyLoc: "ನನ್ನ ಸ್ಥಳ ಬಳಸಿ", saveLoc: "ಸ್ಥಳ ಉಳಿಸಿ", noLoc: "ಇನ್ನೂ ಸ್ಥಳ ಉಳಿಸಿಲ್ಲ",
  saved: "ಉಳಿಸಲಾಗಿದೆ", history: "ಆರ್ಡರ್ ಇತಿಹಾಸ", details: "ವಿವರಗಳು", track: "ಟ್ರ್ಯಾಕ್", reorder: "ಮತ್ತೆ ಆರ್ಡರ್", payUpi: "UPI ಮೂಲಕ ಪಾವತಿ", cancelOrder: "ಆರ್ಡರ್ ರದ್ದು", cancelAsk: "ಈ ಆರ್ಡರ್ ರದ್ದು ಮಾಡಬೇಕೇ?", cancelled: "ರದ್ದಾಗಿದೆ", reordered: "ವಸ್ತುಗಳು ಬಂದಿವೆ. ಪರಿಶೀಲಿಸಿ ಆರ್ಡರ್ ಮಾಡಿ.",
  estimate: "ಅಂದಾಜು", payment: "ಪಾವತಿ", collector: "ಡೆಲಿವರಿ ಪಾಲುದಾರ", back2: "ಹಿಂದೆ", eta: "ತಲುಪುವ ಸಮಯ", noDest: "ಮಾರ್ಗ ನೋಡಲು ಡೆಲಿವರಿ ಸ್ಥಳ ಉಳಿಸಿ.", waitGps: "ಡೆಲಿವರಿ ಪಾಲುದಾರರ ಸ್ಥಳಕ್ಕಾಗಿ ಕಾಯುತ್ತಿದೆ…", liveLater: "ಆರ್ಡರ್ ಹೊರಟಾಗ ಲೈವ್ ಟ್ರ್ಯಾಕಿಂಗ್ ಆರಂಭವಾಗುತ್ತದೆ.",
  deliveredMsg: "ತಲುಪಿಸಲಾಗಿದೆ. ಧನ್ಯವಾದ!", upiOff: "UPI ಪಾವತಿ ಈಗ ಲಭ್ಯವಿಲ್ಲ.", paySuccess: "ಪಾವತಿ ಬಂದಿದೆ", payPending: "ಪಾವತಿ ಬಾಕಿ ಇದೆ.", payFailed: "ಪಾವತಿ ವಿಫಲ. ಯಾವುದೂ ಪಾವತಿಯೆಂದು ಗುರುತಾಗಿಲ್ಲ.", payCancelled: "ಪಾವತಿ ವಿಂಡೋ ಮುಚ್ಚಲಾಗಿದೆ.",
  cod: "ಡೆಲಿವರಿಯಲ್ಲಿ ನಗದು", upiBtn: "UPI", clearBasket: "ಬುಟ್ಟಿ ಖಾಲಿ ಮಾಡಿ", placeOrder: "ಆರ್ಡರ್ ಮಾಡಿ", plus: "ಹೆಚ್ಚು", minus: "ಕಡಿಮೆ", del: "ತೆಗೆ",
  paychoice: "ಹೇಗೆ ಪಾವತಿಸುವಿರಿ?", cash: "ನಗದು", upi: "UPI", paid: "ಪಾವತಿಸಲಾಗಿದೆ", unpaid: "ಇನ್ನೂ ಪಾವತಿಸಿಲ್ಲ", delivery: "ಡೆಲಿವರಿ", total: "ಪುನರ್‌ಕೂಟ ಒಟ್ಟು", shop: "ಅಂಗಡಿ ಬೆಲೆ", save: "ನೀವು ಉಳಿಸುವುದು" });
Object.assign(I18N.te, { qrScan: "ఏదైనా UPI యాప్\u200cతో (GPay, PhonePe, Paytm) ఈ QR స్కాన్ చేయండి", qrAmount: "చెల్లించాల్సిన మొత్తం", qrEstimate: "అంచనా, తుది బిల్లు ఆమోదం తర్వాత", qrRef: "UPI రిఫరెన్స్ నంబర్ (UTR)", qrRefHint: "యాప్\u200cలోని 12 అంకెల నంబర్", qrNote: "బృందం బ్యాంక్ రికార్డుతో మీ చెల్లింపును తనిఖీ చేస్తుంది. ఆ తర్వాతే ఆర్డర్ చెల్లించినట్లు గుర్తిస్తారు.", qrPaid: "నేను చెల్లించాను", qrSaved: "సేవ్ అయ్యింది. మేము మీ చెల్లింపును తనిఖీ చేస్తాము.", voiceOn: "వాయిస్ సమాధానాలు ఆన్", voiceOff: "వాయిస్ సమాధానాలు ఆఫ్", deliveryLoc: "డెలివరీ స్థలం", address: "చిరునామా / గుర్తు", addrHint: "ఇల్లు, వీధి, గుర్తు", useMyLoc: "నా ప్రస్తుత స్థానం వాడండి", saveLoc: "స్థానం సేవ్ చేయండి", noLoc: "ఇంకా స్థానం సేవ్ చేయలేదు",
  saved: "సేవ్ అయ్యింది", history: "ఆర్డర్ చరిత్ర", details: "వివరాలు", track: "ట్రాక్", reorder: "మళ్లీ ఆర్డర్", payUpi: "UPI తో చెల్లించండి", cancelOrder: "ఆర్డర్ రద్దు", cancelAsk: "ఈ ఆర్డర్ రద్దు చేయాలా?", cancelled: "రద్దయింది", reordered: "వస్తువులు వచ్చాయి. చూసి ఆర్డర్ చేయండి.",
  estimate: "అంచనా", payment: "చెల్లింపు", collector: "డెలివరీ భాగస్వామి", back2: "వెనుకకు", eta: "చేరే సమయం", noDest: "మార్గం చూడటానికి డెలివరీ స్థలం సేవ్ చేయండి.", waitGps: "డెలివరీ భాగస్వామి స్థానం కోసం వేచి ఉంది…", liveLater: "ఆర్డర్ బయలుదేరినప్పుడు లైవ్ ట్రాకింగ్ మొదలవుతుంది.",
  deliveredMsg: "డెలివరీ అయ్యింది. ధన్యవాదాలు!", upiOff: "UPI చెల్లింపు ఇప్పుడు అందుబాటులో లేదు.", paySuccess: "చెల్లింపు అందింది", payPending: "చెల్లింపు పెండింగ్‌లో ఉంది.", payFailed: "చెల్లింపు విఫలమైంది. ఏదీ చెల్లించినట్లు నమోదు కాలేదు.", payCancelled: "చెల్లింపు విండో మూసివేయబడింది.",
  cod: "డెలివరీ వద్ద నగదు", upiBtn: "UPI", clearBasket: "బుట్ట ఖాళీ చేయండి", placeOrder: "ఆర్డర్ చేయండి", plus: "ఎక్కువ", minus: "తక్కువ", del: "తొలగించు",
  paychoice: "ఎలా చెల్లిస్తారు?", cash: "నగదు", upi: "UPI", paid: "చెల్లించారు", unpaid: "ఇంకా చెల్లించలేదు", delivery: "డెలివరీ", total: "పునర్‌కూట మొత్తం", shop: "షాపు ధర", save: "మీరు ఆదా చేసేది" });
Object.assign(I18N.hi, { qrScan: "किसी भी UPI ऐप (GPay, PhonePe, Paytm) से यह QR स्कैन करें", qrAmount: "भुगतान की राशि", qrEstimate: "अनुमान, अंतिम बिल मंज़ूरी के बाद", qrRef: "UPI संदर्भ संख्या (UTR)", qrRefHint: "ऐप में दिखने वाला 12 अंकों का नंबर", qrNote: "टीम बैंक रिकॉर्ड से आपका भुगतान जाँचेगी। उसके बाद ही ऑर्डर भुगतान हुआ माना जाएगा।", qrPaid: "मैंने भुगतान कर दिया", qrSaved: "सहेजा गया। हम आपका भुगतान जाँचेंगे।", voiceOn: "आवाज़ में जवाब चालू", voiceOff: "आवाज़ में जवाब बंद", deliveryLoc: "डिलीवरी स्थान", address: "पता / पहचान", addrHint: "घर, गली, पहचान", useMyLoc: "मेरा मौजूदा स्थान लें", saveLoc: "स्थान सहेजें", noLoc: "अभी कोई स्थान सहेजा नहीं गया",
  saved: "सहेजा गया", history: "ऑर्डर इतिहास", details: "विवरण", track: "ट्रैक करें", reorder: "फिर से ऑर्डर", payUpi: "UPI से भुगतान", cancelOrder: "ऑर्डर रद्द करें", cancelAsk: "यह ऑर्डर रद्द करें?", cancelled: "रद्द", reordered: "सामान आ गया। देखकर ऑर्डर करें।",
  estimate: "अनुमान", payment: "भुगतान", collector: "डिलीवरी पार्टनर", back2: "पीछे", eta: "पहुँचने का समय", noDest: "रास्ता देखने के लिए डिलीवरी स्थान सहेजें।", waitGps: "डिलीवरी पार्टनर की लोकेशन का इंतज़ार…", liveLater: "ऑर्डर निकलने पर लाइव ट्रैकिंग शुरू होगी।",
  deliveredMsg: "डिलीवर हो गया। धन्यवाद!", upiOff: "UPI भुगतान अभी उपलब्ध नहीं है।", paySuccess: "भुगतान मिल गया", payPending: "भुगतान लंबित है।", payFailed: "भुगतान विफल। कुछ भी भुगतान चिह्नित नहीं हुआ।", payCancelled: "भुगतान विंडो बंद हो गई।",
  cod: "डिलीवरी पर नकद", upiBtn: "UPI", clearBasket: "टोकरी खाली करें", placeOrder: "ऑर्डर करें", plus: "ज़्यादा", minus: "कम", del: "हटाएँ",
  paychoice: "आप कैसे भुगतान करेंगे?", cash: "नकद", upi: "UPI", paid: "भुगतान हो गया", unpaid: "अभी भुगतान नहीं", delivery: "डिलीवरी", total: "पुनर्कूट कुल", shop: "दुकान की कीमत", save: "आपकी बचत" });
Object.assign(I18N.ta, { qrScan: "எந்த UPI செயலியிலும் (GPay, PhonePe, Paytm) இந்த QR ஐ ஸ்கேன் செய்யுங்கள்", qrAmount: "செலுத்த வேண்டிய தொகை", qrEstimate: "மதிப்பீடு, இறுதி பில் ஒப்புதலுக்குப் பின்", qrRef: "UPI குறிப்பு எண் (UTR)", qrRefHint: "செயலியில் உள்ள 12 இலக்க எண்", qrNote: "குழு வங்கிப் பதிவுடன் உங்கள் கட்டணத்தைச் சரிபார்க்கும். அதன் பிறகே ஆர்டர் செலுத்தப்பட்டதாகக் குறிக்கப்படும்.", qrPaid: "நான் செலுத்திவிட்டேன்", qrSaved: "சேமிக்கப்பட்டது. உங்கள் கட்டணத்தைச் சரிபார்ப்போம்.", voiceOn: "குரல் பதில் இயக்கம்", voiceOff: "குரல் பதில் நிறுத்தம்", addrHint: "வீடு, தெரு, அடையாளம்", noLoc: "இடம் இன்னும் சேமிக்கப்படவில்லை", saved: "சேமிக்கப்பட்டது", cancelAsk: "இந்த ஆர்டரை ரத்து செய்யவா?", cancelled: "ரத்து செய்யப்பட்டது", reordered: "பொருட்கள் வந்துள்ளன. பார்த்து ஆர்டர் செய்யுங்கள்.",
  back2: "பின்", eta: "சென்றடையும் நேரம்", noDest: "வழியைப் பார்க்க டெலிவரி இடத்தைச் சேமிக்கவும்.", waitGps: "சேகரிப்பாளரின் இடத்திற்காகக் காத்திருக்கிறது…", liveLater: "ஆர்டர் புறப்பட்டதும் நேரடிக் கண்காணிப்பு தொடங்கும்.",
  deliveredMsg: "டெலிவரி ஆனது. நன்றி!", upiOff: "UPI கட்டணம் இப்போது இல்லை.", paySuccess: "கட்டணம் பெறப்பட்டது", payPending: "கட்டணம் நிலுவையில் உள்ளது.", payFailed: "கட்டணம் தோல்வி. எதுவும் செலுத்தியதாகக் குறிக்கப்படவில்லை.", payCancelled: "கட்டண சாளரம் மூடப்பட்டது.",
  plus: "அதிகம்", minus: "குறை", paychoice: "எப்படி செலுத்துவீர்கள்?", cash: "பணம்", upi: "UPI", paid: "செலுத்தப்பட்டது", unpaid: "இன்னும் செலுத்தவில்லை", delivery: "டெலிவரி", total: "புனர்கூட்டு மொத்தம்", shop: "கடை விலை", save: "நீங்கள் சேமிப்பது", estTotal: "மதிப்பிட்ட மொத்தம் (புனர்கூட்டு விலை)", estSave: "மதிப்பிட்ட சேமிப்பு", bills: "உங்கள் பில்கள்", noMic: "மைக் கிடைக்கவில்லை. உலாவியில் அனுமதிக்கவும் அல்லது தட்டச்சு செய்யவும்." });
const S = { user: null, lang: (() => { try { return localStorage.getItem("pk_lang") || "en"; } catch (e) { return "en"; } })(), tab: "chats", inChat: false, voiceReply: (() => { try { return localStorage.getItem("pk_mute") !== "1"; } catch (e) { return true; } })(), rec: null, busy: false, audio: null };
const LX = () => I18N[S.lang] || I18N.en;
const T = (k) => LX()[k] ?? I18N.en[k] ?? k;
const setLang = (l) => { S.lang = l; try { localStorage.setItem("pk_lang", l); } catch (e) {} document.documentElement.lang = l; };

// ---------------------------------------------------------------- sign in
async function showSignIn() {
  let villages = [];
  try { villages = (await get("/api/villages")).villages; } catch (e) {}
  const draw = (err = "") => {
    root.innerHTML = `<div class="auth"><div class="card auth-card">
      ${PK.logoFull(240)}<h1>${esc(T("signin"))}</h1><p class="muted">${esc(T("tagline"))}</p>
      <div class="lang-row">${Object.entries(LANGS).map(([k, v]) => `<button type="button" data-l="${k}" class="${k === S.lang ? "on" : ""}">${v}</button>`).join("")}</div>
      <form id="f" autocomplete="on">
        <div class="field"><label for="n">${esc(T("name"))}</label><input id="n" name="name" required maxlength="60" autocomplete="name"></div>
        <div class="field"><label for="p">${esc(T("phone"))}</label><input id="p" name="phone" required inputmode="tel" placeholder="98xxxxxxxx" autocomplete="tel"></div>
        <div class="field"><label for="v">${esc(T("village"))}</label><select id="v">${villages.map((v) => `<option value="${esc(v.id)}">${esc(v.name)}</option>`).join("")}</select></div>
        <div class="err" id="err">${esc(err)}</div>
        <button class="btn" style="width:100%">${esc(T("cont"))}</button>
      </form>
      <p style="margin-top:18px;text-align:center"><a href="/portal.html">${esc(T("staff"))}</a></p></div></div>`;
    root.querySelectorAll(".lang-row button").forEach((b) => b.onclick = () => { const keep = { n: root.querySelector("#n").value, p: root.querySelector("#p").value }; setLang(b.dataset.l); draw(); root.querySelector("#n").value = keep.n; root.querySelector("#p").value = keep.p; });
    root.querySelector("#f").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const r = await post("/api/villager/login", { name: root.querySelector("#n").value, phone: root.querySelector("#p").value, village: root.querySelector("#v").value, lang: S.lang });
        S.user = r.user; await showApp();
      } catch (er) { root.querySelector("#err").textContent = er.message; }
    };
  };
  draw();
}

// ---------------------------------------------------------------- app shell
let msgsEl = null, history = [];
async function showApp() {
  history = (await get("/api/chat/history")).messages;
  S.tab = "chats"; renderShell();
}
function renderShell() {
  root.innerHTML = `<div class="app ${S.inChat ? "in-chat" : ""}">
    <aside class="side">
      <div class="appbar"><div class="top"><span class="logo" style="color:#fff"><span class="logo-mark"><img src="/img/logo-mark.png" alt=""></span>PunarKoota</span>
        <span class="row" style="gap:4px"><button class="icon-btn" id="th" title="${esc(T("theme"))}">${ICON.sun}</button>
        <button class="icon-btn" id="lo2" title="${esc(T("logout"))}" aria-label="${esc(T("logout"))}">${ICON.out}</button></span></div>
        <div class="searchbox">${ICON.search.replace("<svg", "<svg ")}<input id="q" placeholder="${esc(T("search"))}" aria-label="${esc(T("search"))}"></div></div>
      <div class="panel" id="panel"></div>
      <nav class="bottomnav">${[["chats", "chat"], ["orders", "basket"], ["profile", "user"]].map(([k, i]) => `<button data-t="${k}" class="${S.tab === k ? "on" : ""}">${ICON[i]}<span>${esc(T(k))}</span></button>`).join("")}</nav>
    </aside>
    <section class="main" id="main"></section></div>`;
  root.querySelector("#th").onclick = PK.toggleTheme;
  root.querySelector("#lo2").onclick = async () => { try { await post("/api/logout"); } catch (e) { /* already signed out */ } stopAudio(); stopTrack(); S.user = null; S.inChat = false; showSignIn(); };
  root.querySelectorAll(".bottomnav button").forEach((b) => b.onclick = () => { S.tab = b.dataset.t; S.inChat = false; renderShell(); });
  root.querySelector("#q").oninput = (e) => renderPanel(e.target.value.trim().toLowerCase());
  renderPanel("");
  if (S.tab === "chats" || window.innerWidth >= 900) openChat();
  if (S.tab !== "orders") stopTrack();
}
function lastBot() { const m = [...history].reverse().find((x) => x.who === "bot"); return m ? m.text.split("\n")[0] : T("tagline"); }
async function renderPanel(q) {
  const p = root.querySelector("#panel");
  if (S.tab === "chats") {
    const tiles = [
      { id: "assistant", icon: "chat", name: T("assistant"), last: lastBot(), time: history.length ? fmtTime(history[history.length - 1].ts) : "", dot: true },
      { id: "basket", icon: "basket", name: T("basketTile"), last: T("basketHint"), time: "", alt: true }].filter((t) => !q || t.name.toLowerCase().includes(q) || t.last.toLowerCase().includes(q));
    p.innerHTML = tiles.length ? tiles.map((t) => `<button class="tile ${t.id === "assistant" && S.inChat ? "on" : ""}" data-id="${t.id}"><span class="avatar ${t.alt ? "alt" : ""}">${ICON[t.icon]}${t.dot ? '<span class="dot"></span>' : ""}</span>
      <span class="grow"><div class="name">${esc(t.name)}</div><div class="last">${esc(t.last)}</div></span><span class="time">${esc(t.time)}</span></button>`).join("") : `<div class="empty">—</div>`;
    p.querySelectorAll(".tile").forEach((b) => b.onclick = () => { if (b.dataset.id === "basket") { S.tab = "orders"; S.inChat = false; renderShell(); } else openChat(true); });
  } else if (S.tab === "orders") { p.innerHTML = `<div class="page" id="ord"><span class="spinner"></span></div>`; renderOrders(root.querySelector("#ord")); }
  else renderProfile(p);
}

// ---------------------------------------------------------------- orders tab: location, history, details, track, reorder, pay
const STATUS = {
  en: { placed: "Order placed", confirmed: "Confirmed", processing: "Seller processing", ready: "Confirmed by distributor", assigned: "Delivery Partner assigned", out_for_delivery: "Out for delivery", delivered: "Delivered", cancelled: "Cancelled" },
  ta: { placed: "ஆர்டர் செய்யப்பட்டது", confirmed: "உறுதிசெய்யப்பட்டது", processing: "விற்பனையாளர் தயாரிக்கிறார்", ready: "எடுக்கத் தயார்", assigned: "டெலிவரி பார்ட்னர் நியமிக்கப்பட்டார்", out_for_delivery: "டெலிவரிக்கு புறப்பட்டது", delivered: "டெலிவரி ஆனது", cancelled: "ரத்து செய்யப்பட்டது" },
};
const STEPS = ["placed", "confirmed", "processing", "ready", "assigned", "out_for_delivery", "delivered"];
STATUS.kn = { placed: "ಆರ್ಡರ್ ಮಾಡಲಾಗಿದೆ", confirmed: "ದೃಢೀಕರಿಸಲಾಗಿದೆ", processing: "ಮಾರಾಟಗಾರರು ತಯಾರಿಸುತ್ತಿದ್ದಾರೆ", ready: "ಸಂಗ್ರಹಕ್ಕೆ ಸಿದ್ಧ", assigned: "ಡೆಲಿವರಿ ಪಾಲುದಾರರ ನೇಮಕ", out_for_delivery: "ಡೆಲಿವರಿಗೆ ಹೊರಟಿದೆ", delivered: "ತಲುಪಿಸಲಾಗಿದೆ", cancelled: "ರದ್ದಾಗಿದೆ" };
STATUS.te = { placed: "ఆర్డర్ చేశారు", confirmed: "నిర్ధారించారు", processing: "అమ్మకందారు సిద్ధం చేస్తున్నారు", ready: "తీసుకోవడానికి సిద్ధం", assigned: "డెలివరీ భాగస్వామి నియమితులయ్యారు", out_for_delivery: "డెలివరీకి బయలుదేరింది", delivered: "డెలివరీ అయ్యింది", cancelled: "రద్దయింది" };
STATUS.hi = { placed: "ऑर्डर दिया गया", confirmed: "पुष्ट", processing: "विक्रेता तैयार कर रहे हैं", ready: "लेने के लिए तैयार", assigned: "डिलीवरी पार्टनर तय", out_for_delivery: "डिलीवरी के लिए निकला", delivered: "डिलीवर हो गया", cancelled: "रद्द" };
const stLabel = (s) => (STATUS[S.lang] && STATUS[S.lang][s]) || STATUS.en[s] || s;
const PAYSTAT = { en: { unpaid: "Not paid", pending: "Payment pending", paid: "Paid", failed: "Payment failed" },
  kn: { unpaid: "ಪಾವತಿಸಿಲ್ಲ", pending: "ಪಾವತಿ ಬಾಕಿ", paid: "ಪಾವತಿಸಲಾಗಿದೆ", failed: "ಪಾವತಿ ವಿಫಲ" },
  te: { unpaid: "చెల్లించలేదు", pending: "చెల్లింపు పెండింగ్", paid: "చెల్లించారు", failed: "చెల్లింపు విఫలం" },
  hi: { unpaid: "भुगतान नहीं हुआ", pending: "भुगतान लंबित", paid: "भुगतान हो गया", failed: "भुगतान विफल" },
  ta: { unpaid: "செலுத்தவில்லை", pending: "கட்டணம் நிலுவை", paid: "செலுத்தப்பட்டது", failed: "கட்டணம் தோல்வி" } };
const payLabel = (o) => `${o.payment_method === "upi" ? "UPI" : T("cod")} · ${((PAYSTAT[S.lang] || PAYSTAT.en)[o.payment_status]) || o.payment_status}`;
const BASKET = { en: { empty: "empty", "collecting orders": "collecting orders", "waiting for seller quotes": "waiting for seller quotes" },
  kn: { empty: "ಖಾಲಿ", "collecting orders": "ಆರ್ಡರ್ ಸಂಗ್ರಹ ನಡೆಯುತ್ತಿದೆ", "waiting for seller quotes": "ಮಾರಾಟಗಾರರ ದರಪಟ್ಟಿಗೆ ಕಾಯುತ್ತಿದೆ" },
  te: { empty: "ఖాళీ", "collecting orders": "ఆర్డర్లు సేకరిస్తున్నారు", "waiting for seller quotes": "అమ్మకందారుల కోట్‌ల కోసం వేచి ఉంది" },
  hi: { empty: "खाली", "collecting orders": "ऑर्डर जुट रहे हैं", "waiting for seller quotes": "विक्रेताों के कोटेशन का इंतज़ार" },
  ta: { empty: "காலி", "collecting orders": "ஆர்டர்கள் சேகரிக்கப்படுகின்றன", "waiting for seller quotes": "விற்பனையாளர் விலைப்புள்ளிக்குக் காத்திருக்கிறது" } };
const basketLabel = (b) => ((BASKET[S.lang] || BASKET.en)[b]) || b;
const UNITN = { kn: { kg: "ಕೆಜಿ", g: "ಗ್ರಾಂ", l: "ಲೀಟರ್", ml: "ಮಿಲಿ", piece: "ತುಂಡು" }, te: { kg: "కిలో", g: "గ్రాములు", l: "లీటర్", ml: "మి.లీ", piece: "ముక్క" },
  hi: { kg: "किलो", g: "ग्राम", l: "लीटर", ml: "मिली", piece: "नग" }, ta: { kg: "கிலோ", g: "கிராம்", l: "லிட்டர்", ml: "மி.லி", piece: "எண்ணம்" } };
const unitLabel = (u) => ((UNITN[S.lang] || {})[String(u).toLowerCase()]) || u;
const fmtOrderDate = (ts) => new Date(ts * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
let trackTimer = null;
const stopTrack = () => { if (trackTimer) { clearInterval(trackTimer); trackTimer = null; } };

async function renderOrders(el) {
  stopTrack();
  let d, list, cfg, prof;
  try { [d, list, cfg, prof] = await Promise.all([get("/api/my/orders"), get("/api/orders"), get("/api/payments/config"), get("/api/my/location")]); }
  catch (e) { el.innerHTML = `<div class="err">${esc(e.message)}</div>`; return; }
  const orders = list.orders;
  el.innerHTML = `<div class="stack">
    <div class="card" id="loc"><h3>${esc(T("deliveryLoc"))}</h3>
      <div class="field"><label>${esc(T("address"))}</label><input id="addr" maxlength="300" value="${esc(prof.address || "")}" placeholder="${esc(T("addrHint"))}"></div>
      <div class="actions"><button class="btn small outline" id="gps">${esc(T("useMyLoc"))}</button><button class="btn small" id="saveloc">${esc(T("saveLoc"))}</button></div>
      <div id="locmap" class="mapbox small hidden"></div><div class="err" id="locerr"></div>
      <div class="muted" style="font-size:12px">${prof.lat != null ? `✓ ${prof.lat.toFixed(4)}, ${prof.lng.toFixed(4)}` : esc(T("noLoc"))}</div></div>
    <div class="card"><h3>${esc(T("basketTile"))} · ${esc(d.village)}</h3>
      <div class="kv"><span>${d.households_in_basket} ${esc(T("households"))}</span><span></span><span>${esc(T("status"))}</span><span class="badge">${esc(basketLabel(d.basket_status))}</span></div></div>
    <div><h3>${esc(T("history"))}</h3>${orders.length ? orders.map((o) => orderCard(o)).join("") : `<div class="empty">${esc(T("noOrders"))}</div>`}</div></div>`;
  // location picker
  let pick = prof.lat != null ? [prof.lat, prof.lng] : null, lmap = null, lpin = null;
  const showMap = (c) => {
    const box = el.querySelector("#locmap"); box.classList.remove("hidden");
    if (!lmap) { lmap = PKMap.create(box, c, 15); if (lmap) lmap.on("click", (ev) => setPin([ev.latlng.lat, ev.latlng.lng])); }
    if (lmap) { lmap.setView(c, 15); setPin(c); setTimeout(() => lmap.invalidateSize(), 100); }
  };
  const setPin = (c) => { pick = c; if (!lmap) return; if (lpin) lpin.setLatLng(c); else lpin = PKMap.pin(lmap, c[0], c[1], T("deliveryLoc")); };
  if (pick) showMap(pick);
  el.querySelector("#gps").onclick = async () => {
    const err = el.querySelector("#locerr"); err.textContent = "";
    try { const [la, ln] = await PKMap.here(); showMap([la, ln]); } catch (e) { err.textContent = e.message; }
  };
  el.querySelector("#saveloc").onclick = async () => {
    try { await put("/api/my/location", { address: el.querySelector("#addr").value, lat: pick ? pick[0] : null, lng: pick ? pick[1] : null }); toast(T("saved")); renderOrders(el); }
    catch (e) { el.querySelector("#locerr").textContent = e.message; }
  };
  el.querySelectorAll("[data-det]").forEach((b) => b.onclick = () => el.querySelector(`#det${b.dataset.det}`).classList.toggle("hidden"));
  el.querySelectorAll("[data-track]").forEach((b) => b.onclick = () => renderTrack(el, orders.find((o) => o.id === +b.dataset.track)));
  el.querySelectorAll("[data-re]").forEach((b) => b.onclick = async () => {
    try { const r = await post(`/api/orders/${b.dataset.re}/reorder`); history = (await get("/api/chat/history")).messages; S.tab = "chats"; S.inChat = true; renderShell(); toast(T("reordered")); }
    catch (e) { toast(e.message, true); }
  });
  el.querySelectorAll("[data-cancel]").forEach((b) => b.onclick = async () => {
    if (!confirm(T("cancelAsk"))) return;
    try { await post(`/api/orders/${b.dataset.cancel}/cancel`, {}); toast(T("cancelled")); renderOrders(el); } catch (e) { toast(e.message, true); }
  });
  el.querySelectorAll("[data-upi]").forEach((b) => b.onclick = () => payUpi(+b.dataset.upi, el, cfg, b.dataset));
}
function orderCard(o) {
  const stepIdx = STEPS.indexOf(o.status);
  const bar = o.status === "cancelled" ? `<div class="badge bad">${esc(stLabel("cancelled"))}${o.cancelled_reason ? " · " + esc(o.cancelled_reason) : ""}</div>`
    : `<div class="steps">${STEPS.map((s, i) => `<span class="step ${i <= stepIdx ? "on" : ""}" title="${esc(stLabel(s))}"></span>`).join("")}</div><div class="muted" style="font-size:12.5px">${esc(stLabel(o.status))}</div>`;
  const total = o.final_total != null ? rs(o.final_total) : `${rs(o.est_total)} <span class="muted">(${esc(T("estimate"))})</span>`;
  const live = ["assigned", "out_for_delivery"].includes(o.status);
  return `<div class="card ordc"><div class="row"><b>#${o.id}</b><span class="muted">${esc(fmtOrderDate(o.created_at))}</span><span class="grow"></span><span class="badge ${o.status === "cancelled" ? "bad" : o.status === "delivered" ? "" : "warn"}">${esc(stLabel(o.status))}</span></div>
    ${o.lines.map((l) => `<div class="oline"><img src="${esc(l.image)}" alt="" onerror="this.style.visibility='hidden'"><span class="grow"><b>${esc(l.name)}</b><span class="muted">${esc(l.qty)} ${esc(unitLabel(l.unit))}</span></span><span>${l.line_total != null ? rs(l.line_total) : "-"}</span></div>`).join("")}
    <div class="kv"><b>${esc(T("total"))}</b><b>${total}</b><span class="muted">${esc(T("payment"))}</span><span class="badge ${o.payment_status === "paid" ? "" : "warn"}">${esc(payLabel(o))}</span></div>
    ${bar}
    <div class="actions"><button class="btn small outline" data-det="${o.id}">${esc(T("details"))}</button>
      ${o.status !== "cancelled" && o.status !== "placed" && o.status !== "confirmed" ? `<button class="btn small ${live ? "" : "outline"}" data-track="${o.id}">${esc(T("track"))}</button>` : ""}
      <button class="btn small outline" data-re="${o.id}">${esc(T("reorder"))}</button>
      ${o.can_pay_upi || o.can_show_qr ? `<button class="btn small" data-upi="${o.id}" data-amt="${o.final_total != null ? o.final_total : o.est_total}" data-final="${o.final_total != null ? 1 : 0}">${esc(T("payUpi"))}</button>` : ""}
      ${o.can_cancel ? `<button class="btn small danger" data-cancel="${o.id}">${esc(T("cancelOrder"))}</button>` : ""}</div>
    <div id="det${o.id}" class="hidden details">${o.address ? `<div class="muted">📍 ${esc(o.address)}</div>` : ""}${o.collector ? `<div class="muted">${esc(T("collector"))}: ${esc(o.collector)}</div>` : ""}
      <ol class="timeline">${o.events.map((e) => `<li><b>${esc(e.status === "payment" ? T("payment") : stLabel(e.status))}</b> <span class="muted">${esc(fmtOrderDate(e.ts))}${e.note ? " · " + esc(e.note) : ""}</span></li>`).join("")}</ol></div></div>`;
}
function loadScript(src) {
  return new Promise((ok, no) => { if (document.querySelector(`script[src="${src}"]`)) return ok(); const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = () => no(new Error("Could not load the payment window. Check your internet.")); document.head.appendChild(s); });
}
function showQr(orderId, el, cfg, d) {
  const amt = d && d.amt ? Number(d.amt).toFixed(2).replace(/\.00$/, "") : "";
  const back = document.createElement("div"); back.className = "qr-back";
  back.innerHTML = `<div class="qr-box"><h3>${esc(T("payUpi"))} · #${orderId}</h3>
    <img src="${esc(cfg.qr_url)}" alt="UPI QR code" class="qr-img">
    <p><b>${esc(T("qrScan"))}</b>${amt ? `<br>${esc(T("qrAmount"))}: <b>₹${esc(amt)}</b>${d && d.final === "1" ? "" : ` (${esc(T("qrEstimate"))})`}` : ""}</p>
    <div class="field"><label>${esc(T("qrRef"))}</label><input id="qref" maxlength="30" autocomplete="off" placeholder="${esc(T("qrRefHint"))}"></div>
    <p class="muted">${esc(T("qrNote"))}</p><div class="err" id="qerr"></div>
    <div class="row"><button class="btn outline" id="qx">${esc(T("back2"))}</button><button class="btn" id="qok">${esc(T("qrPaid"))}</button></div></div>`;
  document.body.appendChild(back);
  back.querySelector("#qx").onclick = () => back.remove();
  back.querySelector("#qok").onclick = async () => {
    try { await post(`/api/orders/${orderId}/upi/reference`, { reference: back.querySelector("#qref").value }); back.remove(); toast(T("qrSaved")); renderOrders(el); }
    catch (e) { back.querySelector("#qerr").textContent = e.message; }
  };
}
async function payUpi(orderId, el, cfg, d) {
  try {
    if (!cfg.upi_enabled && cfg.qr) return showQr(orderId, el, cfg, d);
    if (!cfg.upi_enabled) { toast(T("upiOff"), true); return; }
    const c = await post(`/api/orders/${orderId}/upi/create`);
    await loadScript("https://checkout.razorpay.com/v1/checkout.js");
    const rz = new Razorpay({ key: c.key_id, amount: c.amount_paise, currency: c.currency, order_id: c.razorpay_order_id, name: "PunarKoota", description: `Order #${orderId}`,
      prefill: { contact: S.user.phone, name: S.user.name }, theme: { color: "#00BF6D" },
      handler: async (resp) => {
        try {
          const r = await post(`/api/orders/${orderId}/upi/verify`, { razorpay_order_id: resp.razorpay_order_id, razorpay_payment_id: resp.razorpay_payment_id, razorpay_signature: resp.razorpay_signature });
          toast(r.status === "success" ? T("paySuccess") : r.status === "pending" ? T("payPending") : T("payFailed"), r.status === "failed");
        } catch (e) { toast(e.message, true); }
        renderOrders(el);
      },
      modal: { ondismiss: () => { toast(T("payCancelled"), true); renderOrders(el); } } });
    rz.on("payment.failed", () => { toast(T("payFailed"), true); renderOrders(el); });
    rz.open();
  } catch (e) { toast(e.message, true); }
}
async function renderTrack(el, o) {
  stopTrack();
  el.innerHTML = `<div class="stack"><button class="btn small outline" id="tb">← ${esc(T("back2"))}</button>
    <div class="card"><h3>${esc(T("track"))} #${o.id} · <span id="tst">${esc(stLabel(o.status))}</span></h3><div id="tinfo" class="muted"></div><div id="tmap" class="mapbox"></div><div class="err" id="terr"></div></div></div>`;
  el.querySelector("#tb").onclick = () => { stopTrack(); renderOrders(el); };
  const dest = o.lat != null ? [o.lat, o.lng] : null;
  const map = PKMap.create(el.querySelector("#tmap"), dest || [12.97, 77.59], 14);
  let cm = null, line = null, lastRoute = 0, fit = false;
  if (map && dest) PKMap.pin(map, dest[0], dest[1], T("deliveryLoc"), "#FE9901");
  const tick = async () => {
    let t; try { t = await get(`/api/orders/${o.id}/track`); } catch (e) { el.querySelector("#terr").textContent = e.message; return; }
    el.querySelector("#tst").textContent = stLabel(t.status);
    const info = [];
    if (t.collector) info.push(`${T("collector")}: ${t.collector}`);
    if (!dest) info.push(T("noDest"));
    const cl = t.collector_location;
    if (t.status === "out_for_delivery" && cl && map) {
      const p = [cl.lat, cl.lng];
      if (cm) cm.setLatLng(p); else cm = PKMap.pin(map, p[0], p[1], T("collector"), "#00BF6D");
      if (dest && Date.now() - lastRoute > 20000) {
        lastRoute = Date.now(); const r = await PKMap.route(p, dest);
        if (line) map.removeLayer(line); line = L.polyline(r.coords, { color: "#00BF6D", weight: 5, dashArray: r.road ? null : "6 8" }).addTo(map);
        info.push(`${T("eta")}: ~${r.minutes} min · ${r.km.toFixed(1)} km${r.road ? "" : " (" + T("straight") + ")"}`);
        if (!fit) { map.fitBounds(L.latLngBounds([p, dest]).pad(0.3)); fit = true; }
      }
    } else if (t.status === "out_for_delivery") info.push(T("waitGps"));
    else if (t.status === "delivered") { info.push(T("deliveredMsg")); stopTrack(); }
    else if (t.status === "cancelled") { info.push(T("cancelled")); stopTrack(); }
    else info.push(T("liveLater"));
    if (info.length) el.querySelector("#tinfo").innerHTML = info.map(esc).join("<br>");
  };
  await tick();
  trackTimer = setInterval(tick, 5000);
}

// ---------------------------------------------------------------- profile tab
function renderProfile(p) {
  p.innerHTML = `<div class="page stack"><div class="card"><div class="row"><span class="avatar">${ICON.user}</span><div><b>${esc(S.user.name)}</b><div class="muted">${esc(S.user.phone)} · ${esc(S.user.village)}</div></div></div></div>
    <div class="card"><div class="field"><label>${esc(T("language"))}</label><div class="lang-row" style="margin:4px 0 0">${Object.entries(LANGS).map(([k, v]) => `<button data-l="${k}" class="${k === S.lang ? "on" : ""}">${v}</button>`).join("")}</div></div>
      <button class="btn outline" id="th2">${esc(T("theme"))}</button></div>
    <button class="btn danger" id="out">${esc(T("logout"))}</button></div>`;
  p.querySelectorAll("[data-l]").forEach((b) => b.onclick = () => { setLang(b.dataset.l); renderShell(); });
  p.querySelector("#th2").onclick = PK.toggleTheme;
  p.querySelector("#out").onclick = async () => { await post("/api/logout"); S.user = null; S.inChat = false; showSignIn(); };
}

// ---------------------------------------------------------------- conversation
function openChat(narrow) {
  if (narrow) S.inChat = true;
  const app = root.querySelector(".app"); if (app) app.classList.toggle("in-chat", S.inChat);
  const main = root.querySelector("#main");
  main.innerHTML = `<header class="chat-head"><button class="icon-btn back" id="bk" aria-label="Back">${ICON.back}</button><span class="avatar">${ICON.chat}<span class="dot"></span></span>
      <div class="grow"><b>${esc(T("assistant"))}</b><div class="muted" style="font-size:12px">${esc(T("online"))}</div></div>
      <button class="icon-btn" id="vs" aria-label="${esc(T("voiceOn"))}" title="${esc(T("voiceOn"))}">${S.voiceReply ? ICON.speaker : "🔇"}</button>
      <button class="icon-btn" id="ms" aria-label="${esc(T("search"))}">${ICON.search}</button></header>
    <div class="chips hidden" id="srch"><input class="field" style="flex:1;border:1.5px solid var(--line);border-radius:20px;padding:6px 12px;background:var(--surface)" id="sq" placeholder="${esc(T("search"))}"></div>
    <div class="msgs" id="msgs" aria-live="polite"></div>
    <div class="chips" id="chips"></div>
    <div class="input-bar" id="bar"></div>`;
  msgsEl = main.querySelector("#msgs");
  main.querySelector("#vs").onclick = (e) => { S.voiceReply = !S.voiceReply; try { localStorage.setItem("pk_mute", S.voiceReply ? "0" : "1"); } catch (x) { /* ignore */ }
    if (!S.voiceReply) stopAudio(); e.currentTarget.innerHTML = S.voiceReply ? ICON.speaker : "🔇"; toast(S.voiceReply ? T("voiceOn") : T("voiceOff")); };
  main.querySelector("#bk").onclick = () => { S.inChat = false; stopAudio(); renderShell(); };
  main.querySelector("#ms").onclick = () => { const s = main.querySelector("#srch"); s.classList.toggle("hidden"); if (!s.classList.contains("hidden")) main.querySelector("#sq").focus(); else filterMsgs(""); };
  main.querySelector("#sq").oninput = (e) => filterMsgs(e.target.value.trim().toLowerCase());
  drawInputBar();
  if (!history.length) { startConversation(); } else { history.forEach((m) => addMsg(m.who, m.text, m.payload, m.ts, false)); lockOld(); scroll(); }
  drawChips();
}
function filterMsgs(q) { msgsEl.querySelectorAll(".msg").forEach((m) => m.classList.toggle("hidden", !!q && !m.textContent.toLowerCase().includes(q))); }
function drawChips(stage) {
  const c = root.querySelector("#chips"); if (!c) return;
  const first = !stage || stage === "collect";
  c.innerHTML = first ? `<span class="muted" style="font-size:13px;align-self:center">${esc(T("examples"))}:</span>` + T("example").map((x) => `<button class="chip" data-x="${esc(x)}">${esc(x)}</button>`).join("") : `<button class="chip" data-x="stop">${esc(T("stop"))}</button>`;
  c.querySelectorAll(".chip").forEach((b) => b.onclick = () => send(b.dataset.x));
}
const scroll = () => { if (msgsEl) msgsEl.scrollTop = msgsEl.scrollHeight; };
function lockOld() { msgsEl.querySelectorAll(".actions.live, .variety.live").forEach((a) => { a.classList.remove("live"); a.querySelectorAll("button").forEach((b) => b.disabled = true); }); }

function addMsg(who, text, payload = {}, ts, live = true) {
  const me = who === "me";
  const row = document.createElement("div"); row.className = "msg " + (me ? "me" : "bot");
  const lines = esc(payload.display_text || text).replace(/\n/g, "<br>");
  const staged = !me && live && (payload.stage === "confirm" || payload.stage === "change" || payload.stage === "payment");
  const editable = !me && live && payload.stage === "confirm" && payload.card && !payload.card.confirmed;
  let extra = "";
  if (!me && payload.images && payload.images.length) {
    extra += `<div class="variety ${live ? "live" : ""}">${payload.images.map((im, i) => {
      const cap = String(im.caption || "").replace(/^\d+\.\s*/, ""); const [nm, ...rest] = cap.split(" - ");
      return `<button class="vcard" data-n="${i + 1}" ${live ? "" : "disabled"}><span class="num">${i + 1}</span>${im.has_image ? `<img src="${esc(im.url)}" alt="${esc(nm)}" loading="lazy">` : `<div class="ph"></div>`}<span class="cap"><b>${esc(nm)}</b>${esc(rest.join(" - "))}</span></button>`;
    }).join("")}</div>`;
  }
  if (!me && payload.card) {
    const c = payload.card;
    extra += `<div class="order-card"><h4><span>${esc(c.confirmed ? T("confirmed") : T("assistant"))}</span>${c.confirmed ? '<span class="badge">✓</span>' : ""}</h4>${c.lines.map((l) => `<div class="oline">
      <img src="${esc(l.image)}" alt="" onerror="this.style.visibility='hidden'"><span class="grow"><b>${esc(l.name)}</b><span class="muted">${esc(l.qty)}</span>${editable ? `<span class="qty-ctl"><button class="qb" data-op="dec" data-id="${esc(l.item_id)}" aria-label="${esc(T("minus"))}">−</button><button class="qb" data-op="inc" data-id="${esc(l.item_id)}" aria-label="${esc(T("plus"))}">+</button><button class="qb del" data-op="remove" data-id="${esc(l.item_id)}" aria-label="${esc(T("del"))}">🗑</button></span>` : ""}</span><b>${rs(l.group)}</b></div>`).join("")}
      <div class="otot"><div class="kv"><span>${esc(T("total"))}</span><b>${rs(c.group_total)}</b><span class="muted">${esc(T("shop"))}</span><span class="muted">${rs(c.shop_total)}</span><span>${esc(T("save"))}</span><b class="save">${rs(c.saving)}</b></div></div>
      </div>`;
    // buttons are built below (array above is only a marker) to keep the template readable
  }
  row.innerHTML = (me ? "" : `<span class="mini">${ICON.logo}</span>`) + `<div class="col"><div class="bubble">${payload.voice ? `<span class="voice">🎤 ${esc(T("heard"))}</span>` : ""}${lines}
    ${me ? "" : `<button class="spk" aria-label="speak">${ICON.speaker}</button>`}<span class="meta">${ts ? fmtTime(ts) : fmtTime(Date.now() / 1000)}</span></div>${extra}${staged ? '<div class="actions live"></div>' : ""}</div>`;
  // order card action buttons
  const act = row.querySelector(".actions.live");
  if (act) {
    const sets = payload.stage === "payment" ? [["1", "cod"], ["2", "upiBtn"], ["no", "back"]] : payload.stage === "change" ? [["1", "add"], ["2", "remove"], ["3", "restart"], ["4", "back"]] : [["1", "placeOrder"], ["2", "again"], ["3", "change"], ["4", "bill"]];
    act.innerHTML = sets.map(([n, k]) => `<button class="btn small ${(n === "1" && (k === "placeOrder" || k === "cod")) ? "" : "outline"}" data-send="${n}">${esc(T(k))}</button>`).join("") + (editable ? `<button class="btn small danger" data-op="clear">${esc(T("clearBasket"))}</button>` : "");
  }
  row.querySelectorAll("[data-send]").forEach((b) => b.onclick = () => send(b.dataset.send));
  row.querySelectorAll("[data-op]").forEach((b) => b.onclick = () => basketOp(b.dataset.op, b.dataset.id));
  row.querySelectorAll(".vcard").forEach((b) => b.onclick = () => send(b.dataset.n));
  const spk = row.querySelector(".spk"); if (spk) spk.onclick = () => speak(text);
  msgsEl.appendChild(row); scroll();
  return row;
}
function typing(on) {
  const old = msgsEl.querySelector(".typing-row"); if (old) old.remove();
  if (on) { const r = document.createElement("div"); r.className = "msg bot typing-row"; r.innerHTML = `<span class="mini">${ICON.logo}</span><div class="bubble typing"><i></i><i></i><i></i></div>`; msgsEl.appendChild(r); scroll(); }
}
function showReply(reply, byVoice) {
  typing(false); lockOld();
  const row = addMsg("bot", reply.text, { images: reply.images, card: reply.card, stage: reply.stage, display_text: reply.display_text }, null, true);
  history.push({ who: "bot", text: reply.text, payload: {}, ts: Date.now() / 1000 });
  drawChips(reply.stage);
  if (S.voiceReply) speak(reply.speech || reply.text);   // every bot reply is read aloud unless the speaker is switched off
  if (reply.done || reply.cancelled) { lockOld(); }
  return row;
}
let starting = false;
async function startConversation() {
  if (starting || history.length) return;
  starting = true;
  try { const r = await post("/api/chat/start", { lang: S.lang }); showReply(r.reply, false); }
  catch (e) { toast(e.message, true); }
  starting = false;
}
async function basketOp(op, id) {
  if (S.busy) return; S.busy = true;
  try { const r = await post("/api/chat/basket", { op, item_id: id }); lockOld(); showReply(r.reply, false); } catch (e) { toast(e.message, true); }
  S.busy = false;
}
async function send(text, voiceMeta) {
  text = (text || "").trim(); if (!text || S.busy) return;
  S.busy = true; lockOld();
  addMsg("me", text, { voice: !!voiceMeta }); history.push({ who: "me", text, ts: Date.now() / 1000 }); typing(true);
  try { const r = await post("/api/chat/message", { text, lang: S.lang }); showReply(r.reply, !!voiceMeta); }
  catch (e) { typing(false); toast(e.message, true); if (e.status === 401) showSignIn(); }
  S.busy = false;
}

// ---------------------------------------------------------------- speech output
function stopAudio() { if (S.audio) { S.audio.pause(); S.audio = null; } if (window.speechSynthesis) speechSynthesis.cancel(); }
async function speak(text) {
  stopAudio();
  const clean = String(text || "").replace(/[*#]/g, "");
  try {
    const res = await fetch("/api/chat/tts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: clean, lang: S.lang }), credentials: "same-origin" });
    if (res.status === 200) { const url = URL.createObjectURL(await res.blob()); S.audio = new Audio(url); await S.audio.play(); return; }
  } catch (e) { /* fall back to the browser voice below */ }
  if (window.speechSynthesis) { const u = new SpeechSynthesisUtterance(clean); u.lang = SPEECH[S.lang]; speechSynthesis.speak(u); }
}

// ---------------------------------------------------------------- input bar and voice recording
function drawInputBar() {
  const bar = root.querySelector("#bar");
  bar.innerHTML = `<button class="icon-btn mic" id="mic" aria-label="${esc(T("speak"))}">${ICON.mic}</button>
    <div class="field-wrap"><input id="tx" placeholder="${esc(T("type"))}" autocomplete="off" maxlength="500"></div>
    <button class="icon-btn sendb" id="sd" aria-label="${esc(T("send"))}">${ICON.send}</button>`;
  const tx = bar.querySelector("#tx");
  const go = () => { const v = tx.value; tx.value = ""; send(v); };
  bar.querySelector("#sd").onclick = go; tx.onkeydown = (e) => { if (e.key === "Enter") go(); };
  bar.querySelector("#mic").onclick = startRecording;
}
async function startRecording() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { toast(T("noMic"), true); return; }
  stopAudio();
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
  catch (e) { toast(T("noMic"), true); return; }
  const AC = window.AudioContext || window.webkitAudioContext, ctx = new AC();
  const src = ctx.createMediaStreamSource(stream), an = ctx.createAnalyser(); an.fftSize = 1024; src.connect(an);
  const rec = new MediaRecorder(stream), chunks = [];
  rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
  const bar = root.querySelector("#bar");
  bar.innerHTML = `<button class="icon-btn" id="rc" aria-label="${esc(T("cancel"))}">${ICON.stop}</button><div class="rec"><span class="pulse"></span><span class="t" id="rt">0:00</span><canvas id="wv" height="28"></canvas><span class="lbl">${esc(T("listening"))}</span></div>
    <button class="icon-btn sendb" id="rs" aria-label="${esc(T("tapsend"))}">${ICON.send}</button>`;
  const cv = bar.querySelector("#wv"), g = cv.getContext("2d"), buf = new Float32Array(an.fftSize), bars = [];
  const st = { t0: performance.now(), spoke: false, lastVoice: performance.now(), noise: [], cancelled: false, done: false };
  const finish = (cancel) => { if (st.done) return; st.done = true; st.cancelled = cancel; clearInterval(tick); if (rec.state !== "inactive") rec.stop(); stream.getTracks().forEach((t) => t.stop()); };
  const tick = setInterval(() => {
    an.getFloatTimeDomainData(buf); let s = 0; for (const v of buf) s += v * v; const rms = Math.sqrt(s / buf.length), now = performance.now(), el = (now - st.t0) / 1000;
    if (el < 0.5) st.noise.push(rms); const noise = st.noise.length ? st.noise.reduce((a, b) => a + b, 0) / st.noise.length : 0, thr = Math.max(noise * 3, 0.015);
    if (rms > thr) { st.spoke = true; st.lastVoice = now; }
    bars.push(Math.min(1, rms * 8)); if (bars.length > 60) bars.shift();
    cv.width = cv.clientWidth; g.clearRect(0, 0, cv.width, 28); g.fillStyle = "#00BF6D"; bars.forEach((v, i) => { const h = 3 + v * 24; g.fillRect(i * (cv.width / 60), 14 - h / 2, 3, h); });
    bar.querySelector("#rt").textContent = Math.floor(el / 60) + ":" + String(Math.floor(el % 60)).padStart(2, "0");
    // same rule as the laptop recorder: stop after 4 s of silence once speech began, or 8 s with no speech, or 90 s total
    if ((st.spoke && now - st.lastVoice > 4000) || (!st.spoke && el > 8) || el > 90) finish(false);
  }, 100);
  rec.onstop = async () => {
    ctx.close(); drawInputBar();
    if (st.cancelled) return;
    if (!st.spoke) { toast(T("nothing"), true); return; }
    try {
      typing(true); const wav = await toWav16k(new Blob(chunks, { type: rec.mimeType }));
      const r = await PK.api("POST", `/api/chat/voice?lang=${S.lang}`, undefined, { raw: wav, type: "audio/wav" });
      typing(false); addMsg("me", r.transcript, { voice: true }); history.push({ who: "me", text: r.transcript, ts: Date.now() / 1000 });
      showReply(r.reply, true);
    } catch (e) { typing(false); toast(e.message, true); }
  };
  bar.querySelector("#rc").onclick = () => finish(true); bar.querySelector("#rs").onclick = () => finish(false);
  rec.start();
}
async function toWav16k(blob) {
  const AC = window.AudioContext || window.webkitAudioContext, ctx = new AC();
  const audio = await ctx.decodeAudioData(await blob.arrayBuffer()); ctx.close();
  const off = new OfflineAudioContext(1, Math.max(1, Math.ceil(audio.duration * 16000)), 16000), s = off.createBufferSource();
  s.buffer = audio; s.connect(off.destination); s.start();
  const f = (await off.startRendering()).getChannelData(0);
  let peak = 0; for (let i = 0; i < f.length; i++) peak = Math.max(peak, Math.abs(f[i]));
  const gain = peak > 0 ? Math.min(0.9 / peak, 8) : 1, out = new DataView(new ArrayBuffer(44 + f.length * 2));
  const w = (o, str) => [...str].forEach((c, i) => out.setUint8(o + i, c.charCodeAt(0)));
  w(0, "RIFF"); out.setUint32(4, 36 + f.length * 2, true); w(8, "WAVEfmt "); out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 1, true);
  out.setUint32(24, 16000, true); out.setUint32(28, 32000, true); out.setUint16(32, 2, true); out.setUint16(34, 16, true); w(36, "data"); out.setUint32(40, f.length * 2, true);
  for (let i = 0; i < f.length; i++) out.setInt16(44 + i * 2, Math.max(-1, Math.min(1, f[i] * gain)) * 32767, true);
  return out.buffer;
}

// ---------------------------------------------------------------- start
(async () => {
  PK.applyTheme(); document.documentElement.lang = S.lang;
  try { const me = await get("/api/me"); if (me.user && me.user.role === "villager") { S.user = me.user; return showApp(); } } catch (e) {}
  showSignIn();
})();
})();
