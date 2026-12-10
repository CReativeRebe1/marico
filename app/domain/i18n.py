"""Language codes and the deterministic sentences the agent must not improvise."""
from __future__ import annotations

import re

LANG_CODE = {"hindi": "hi-IN", "english": "en-IN", "tamil": "ta-IN", "telugu": "te-IN", "gujarati": "gu-IN",
             "marathi": "mr-IN", "kannada": "kn-IN", "malayalam": "ml-IN", "bengali": "bn-IN",
             "odia": "od-IN", "assamese": "as-IN"}
LANG_NAME = {v: k.title() for k, v in LANG_CODE.items()}
TTS_LANGS = set(LANG_CODE.values()) - {"as-IN"}

_KEYS = ["greet", "intro", "item", "total", "ask", "done", "rupees", "filler1", "filler2", "filler3", "bye", "again"]
_T = {
    "en-IN": ["Hello, I am calling from Marico and {distributor}. This is an automated call and it is being recorded. Am I speaking with {shop}, and do you have two minutes?",
              "Let me read your order back.", "{qty} units of {name}", "Total {total} rupees.", "Shall I confirm it?",
              "Your order is confirmed. {distributor} will deliver it.", "rupees", "One moment.", "Let me check.",
              "Sure, just a second.", "Thank you, have a good day.", "Sorry, could you say that again?"],
    "hi-IN": ["नमस्ते जी, मैं Marico और {distributor} की तरफ़ से बोल रही हूँ। यह एक automated call है और इसे record किया जा रहा है। क्या मेरी बात {shop} से हो रही है, और दो मिनट बात कर सकते हैं?",
              "आपका order दोहरा देती हूँ।", "{name} के {qty} pieces", "कुल {total} रुपये।", "क्या मैं confirm कर दूँ?",
              "आपका order confirm हो गया है। {distributor} से delivery होगी।", "रुपये", "जी, एक second।", "देखती हूँ।",
              "अच्छा जी।", "धन्यवाद जी, आपका दिन अच्छा रहे।", "माफ़ कीजिए, एक बार फिर बताइए?"],
    "mr-IN": ["नमस्कार, मी Marico आणि {distributor} कडून बोलत आहे. हा एक automated call आहे आणि तो record केला जात आहे. मी {shop} शी बोलत आहे का, आणि दोन मिनिटे आहेत का?",
              "तुमची order पुन्हा सांगते.", "{name} चे {qty} pieces", "एकूण {total} रुपये.", "मी confirm करू का?",
              "तुमची order confirm झाली आहे. {distributor} कडून delivery होईल.", "रुपये", "एक क्षण.", "बघते.",
              "हो, जरा थांबा.", "धन्यवाद.", "माफ करा, पुन्हा सांगाल का?"],
    "gu-IN": ["નમસ્તે, હું Marico અને {distributor} તરફથી બોલું છું. આ એક automated call છે અને તે record થઈ રહ્યો છે. શું હું {shop} સાથે વાત કરું છું, અને બે મિનિટ છે?",
              "તમારો order ફરી કહું છું.", "{name} ના {qty} pieces", "કુલ {total} રૂપિયા.", "હું confirm કરું?",
              "તમારો order confirm થઈ ગયો છે. {distributor} થી delivery થશે.", "રૂપિયા", "એક ક્ષણ.", "જોઉં છું.",
              "હા, જરા.", "આભાર.", "માફ કરશો, ફરી કહેશો?"],
    "ta-IN": ["வணக்கம், நான் Marico மற்றும் {distributor} சார்பாக பேசுகிறேன். இது ஒரு automated call, இது பதிவு செய்யப்படுகிறது. {shop} தானே, இரண்டு நிமிடம் பேசலாமா?",
              "உங்கள் order-ஐ மீண்டும் சொல்கிறேன்.", "{name} {qty} pieces", "மொத்தம் {total} ரூபாய்.", "Confirm செய்யட்டுமா?",
              "உங்கள் order confirm ஆகிவிட்டது. {distributor} delivery செய்வார்கள்.", "ரூபாய்", "ஒரு நிமிடம்.", "பார்க்கிறேன்.",
              "சரி.", "நன்றி.", "மன்னிக்கவும், மீண்டும் சொல்ல முடியுமா?"],
    "te-IN": ["నమస్కారం, నేను Marico మరియు {distributor} తరఫున మాట్లాడుతున్నాను. ఇది ఒక automated call, ఇది record అవుతోంది. {shop} వారేనా, రెండు నిమిషాలు మాట్లాడవచ్చా?",
              "మీ order మళ్ళీ చెబుతాను.", "{name} {qty} pieces", "మొత్తం {total} రూపాయలు.", "Confirm చేయనా?",
              "మీ order confirm అయింది. {distributor} delivery చేస్తారు.", "రూపాయలు", "ఒక్క క్షణం.", "చూస్తాను.",
              "సరే.", "ధన్యవాదాలు.", "క్షమించండి, మళ్ళీ చెబుతారా?"],
    "kn-IN": ["ನಮಸ್ಕಾರ, ನಾನು Marico ಮತ್ತು {distributor} ಪರವಾಗಿ ಮಾತನಾಡುತ್ತಿದ್ದೇನೆ. ಇದು automated call ಆಗಿದ್ದು, ಇದನ್ನು record ಮಾಡಲಾಗುತ್ತಿದೆ. {shop} ಅವರೇನಾ, ಎರಡು ನಿಮಿಷ ಮಾತನಾಡಬಹುದಾ?",
              "ನಿಮ್ಮ order ಮತ್ತೆ ಹೇಳುತ್ತೇನೆ.", "{name} {qty} pieces", "ಒಟ್ಟು {total} ರೂಪಾಯಿ.", "Confirm ಮಾಡಲೇ?",
              "ನಿಮ್ಮ order confirm ಆಗಿದೆ. {distributor} delivery ಮಾಡುತ್ತಾರೆ.", "ರೂಪಾಯಿ", "ಒಂದು ಕ್ಷಣ.", "ನೋಡುತ್ತೇನೆ.",
              "ಸರಿ.", "ಧನ್ಯವಾದಗಳು.", "ಕ್ಷಮಿಸಿ, ಮತ್ತೆ ಹೇಳುತ್ತೀರಾ?"],
    "ml-IN": ["നമസ്കാരം, ഞാൻ Marico, {distributor} എന്നിവർക്ക് വേണ്ടിയാണ് വിളിക്കുന്നത്. ഇത് ഒരു automated call ആണ്, ഇത് record ചെയ്യുന്നുണ്ട്. {shop} അല്ലേ, രണ്ട് മിനിറ്റ് സംസാരിക്കാമോ?",
              "നിങ്ങളുടെ order ഒന്നുകൂടി പറയാം.", "{name} {qty} pieces", "ആകെ {total} രൂപ.", "Confirm ചെയ്യട്ടേ?",
              "നിങ്ങളുടെ order confirm ആയി. {distributor} delivery ചെയ്യും.", "രൂപ", "ഒരു നിമിഷം.", "നോക്കട്ടെ.",
              "ശരി.", "നന്ദി.", "ക്ഷമിക്കണം, ഒന്നുകൂടി പറയാമോ?"],
    "bn-IN": ["নমস্কার, আমি Marico এবং {distributor}-এর তরফ থেকে বলছি। এটি একটি automated call এবং এটি record করা হচ্ছে। আমি কি {shop}-এর সাথে কথা বলছি, দুই মিনিট সময় হবে?",
              "আপনার order আবার বলছি।", "{name} {qty} pieces", "মোট {total} টাকা।", "Confirm করে দেব?",
              "আপনার order confirm হয়েছে। {distributor} delivery দেবে।", "টাকা", "এক মুহূর্ত।", "দেখছি।",
              "আচ্ছা।", "ধন্যবাদ।", "মাফ করবেন, আবার বলবেন?"],
    "od-IN": ["ନମସ୍କାର, ମୁଁ Marico ଏବଂ {distributor} ତରଫରୁ କହୁଛି। ଏହା ଏକ automated call ଏବଂ ଏହାକୁ record କରାଯାଉଛି। ମୁଁ {shop} ସହ କଥା ହେଉଛି କି, ଦୁଇ ମିନିଟ୍ ସମୟ ଅଛି?",
              "ଆପଣଙ୍କ order ପୁଣି କହୁଛି।", "{name} {qty} pieces", "ମୋଟ {total} ଟଙ୍କା।", "Confirm କରିଦେବି?",
              "ଆପଣଙ୍କ order confirm ହୋଇଗଲା। {distributor} delivery କରିବେ।", "ଟଙ୍କା", "ଗୋଟିଏ ମୁହୂର୍ତ୍ତ।", "ଦେଖୁଛି।",
              "ଠିକ୍ ଅଛି।", "ଧନ୍ୟବାଦ।", "କ୍ଷମା କରିବେ, ପୁଣି କହିବେ?"],
    "as-IN": ["নমস্কাৰ, মই Marico আৰু {distributor}ৰ হৈ কৈছোঁ। এইটো এটা automated call আৰু ইয়াক record কৰি থকা হৈছে। মই {shop}ৰ লগত কথা পাতিছোঁ নেকি? আমি হিন্দী বা English-তো কথা পাতিব পাৰোঁ।",
              "আপোনাৰ order আকৌ কওঁ।", "{name} {qty} pieces", "মুঠ {total} টকা।", "Confirm কৰি দিম নেকি?",
              "আপোনাৰ order confirm হ'ল। {distributor}এ delivery দিব।", "টকা", "অলপ ৰ'ব।", "চাওঁ।",
              "বাৰু।", "ধন্যবাদ।", "ক্ষমা কৰিব, আকৌ ক'বনে?"],
}
STRINGS = {lang: dict(zip(_KEYS, vals)) for lang, vals in _T.items()}

SCRIPT_RANGE = {"hi-IN": "ऀ-ॿ", "mr-IN": "ऀ-ॿ", "bn-IN": "ঀ-৿",
                "as-IN": "ঀ-৿", "gu-IN": "઀-૿", "od-IN": "଀-୿",
                "ta-IN": "஀-௿", "te-IN": "ఀ-౿", "kn-IN": "ಀ-೿",
                "ml-IN": "ഀ-ൿ"}


_ENGLISH_WORDS = set("a am an and any are can confirm correct could don't for i i'm im is it just me my need no not of "
                     "only please send speaking that the this want we what will with yes you your".split())
_HINGLISH_WORDS = set("haan ha nahi nahin hai hain bhai bhej bhejo chahiye kar karo kardo dena de ke ka ki mein aur "
                      "bas kal theek thik achha acha ji".split())


def detect_switch(text: str, current: str) -> str | None:
    """The language the retailer has clearly moved to, or None. Romanized Hindi does not count as English."""
    counts = {lang: len(re.findall(f"[{rng}]", text)) for lang, rng in SCRIPT_RANGE.items()}
    counts = {lang: n for lang, n in counts.items() if n}
    if counts:
        # Shared scripts (Hindi/Marathi, Bengali/Assamese) keep the current language.
        if current in counts:
            return None
        best = max(counts, key=counts.get)
        return best if counts[best] >= 6 else None
    spoken = re.findall(r"[a-z']+", text.lower())
    if current != "en-IN" and sum(w in _ENGLISH_WORDS for w in spoken) >= 3 and not _HINGLISH_WORDS & set(spoken):
        return "en-IN"
    return None


def code(language: str) -> str:
    if language in STRINGS:
        return language
    return LANG_CODE.get((language or "").strip().lower(), "hi-IN")


def t(lang: str, key: str, **kw) -> str:
    return STRINGS.get(lang, STRINGS["en-IN"])[key].format(**kw)


def money(value: float) -> str:
    return f"{value:,.0f}"


def read_back(lang: str, rows: list[dict], total: float) -> str:
    items = ", ".join(t(lang, "item", qty=r["qty_units"], name=f"{r['name']} {r['pack']}") for r in rows)
    return f"{t(lang, 'intro')} {items}. {t(lang, 'total', total=money(total))} {t(lang, 'ask')}"


def script_ok(text: str, lang: str) -> bool:
    """False when an Indic-language reply came back romanized, which TTS reads badly."""
    rng = SCRIPT_RANGE.get(lang)
    if not rng:
        return True
    return bool(re.search(f"[{rng}]", text)) or len(text.split()) <= 3


def for_tts(text: str, lang: str) -> str:
    rupees = t(lang, "rupees")
    text = re.sub(r"[*_#`]+", "", text)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = re.sub(r"(?:₹|\bRs\.?|\bINR)\s*(\d+(?:\.\d+)?)", rf"\1 {rupees}", text)
    return re.sub(r"\s+", " ", text).strip()
