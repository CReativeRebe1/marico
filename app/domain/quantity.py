"""Quantity parsing. Boxes and vague amounts always clarify; nothing is guessed."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass
class Qty:
    status: str                 # OK | CLARIFY
    value: float | None = None
    reason: str | None = None   # unit_box | vague_qty | no_qty


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = text.replace("़", "")  # Devanagari nukta: डेढ़ == डेढ
    return "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in text)


def words(text: str) -> list[str]:
    return [w for w in re.split(r"[\s,.!?;:।\"'()\-]+", norm(text)) if w]


# 1-10, then 12, 15, 20, 25, 30, 50 for each language.
_VALUES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30, 50]
_LANG_NUMBERS = [
    "one two three four five six seven eight nine ten twelve fifteen twenty twentyfive thirty fifty",
    "ek do teen char paanch chhe saat aath nau das barah pandrah bees pachees tees pachaas",
    "एक दो तीन चार पांच छह सात आठ नौ दस बारह पंद्रह बीस पच्चीस तीस पचास",
    "एक दोन तीन चार पाच सहा सात आठ नऊ दहा बारा पंधरा वीस पंचवीस तीस पन्नास",
    "એક બે ત્રણ ચાર પાંચ છ સાત આઠ નવ દસ બાર પંદર વીસ પચીસ ત્રીસ પચાસ",
    "ஒன்று இரண்டு மூன்று நான்கு ஐந்து ஆறு ஏழு எட்டு ஒன்பது பத்து பன்னிரண்டு பதினைந்து இருபது இருபத்தைந்து முப்பது ஐம்பது",
    "ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది పన్నెండు పదిహేను ఇరవై ఇరవైఐదు ముప్పై యాభై",
    "ಒಂದು ಎರಡು ಮೂರು ನಾಲ್ಕು ಐದು ಆರು ಏಳು ಎಂಟು ಒಂಬತ್ತು ಹತ್ತು ಹನ್ನೆರಡು ಹದಿನೈದು ಇಪ್ಪತ್ತು ಇಪ್ಪತ್ತೈದು ಮೂವತ್ತು ಐವತ್ತು",
    "ഒന്ന് രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒമ്പത് പത്ത് പന്ത്രണ്ട് പതിനഞ്ച് ഇരുപത് ഇരുപത്തഞ്ച് മുപ്പത് അമ്പത്",
    "এক দুই তিন চার পাঁচ ছয় সাত আট নয় দশ বারো পনেরো কুড়ি পঁচিশ ত্রিশ পঞ্চাশ",
    "ଏକ ଦୁଇ ତିନି ଚାରି ପାଞ୍ଚ ଛଅ ସାତ ଆଠ ନଅ ଦଶ ବାର ପନ୍ଦର କୋଡ଼ିଏ ପଚିଶ ତିରିଶ ପଚାଶ",
    "এক দুই তিনি চাৰি পাঁচ ছয় সাত আঠ ন দহ বাৰ পোন্ধৰ বিশ পঁচিশ ত্ৰিশ পঞ্চাশ",
]
NUMBERS: dict[str, float] = {}
for _line in _LANG_NUMBERS:
    for _w, _v in zip(_line.split(), _VALUES):
        NUMBERS.setdefault(norm(_w), _v)

_FRACTIONS = {"dedh": 1.5, "डेढ": 1.5, "dhai": 2.5, "dhaai": 2.5, "ढाई": 2.5, "અઢી": 2.5, "દોઢ": 1.5,
              "अडीच": 2.5, "दीड": 1.5, "aadha": 0.5, "आधा": 0.5, "half": 0.5}
_PREFIX = {"sawa": 0.25, "सवा": 0.25, "paune": -0.25, "पौने": -0.25, "sade": 0.5, "saade": 0.5, "साढे": 0.5}
_DOZEN = {norm(w) for w in "dozen dozens darjan darzan dajan दर्जन दरजन डझन ડઝન டஜன் డజను ಡಜನ್ ഡസൻ ডজন ଡଜନ".split()}
_BOX = {norm(w) for w in (
    "box boxes case cases carton cartons crate crates peti petti patti pati dabba dabbe "
    "पेटी पेटियां पेटियाँ पत्ती डिब्बा डिब्बे बॉक्स बक्सा कार्टन केस खोका खोके પેટી બોક્સ "
    "பெட்டி பாக்ஸ் పెట్టె బాక్స్ ಪೆಟ್ಟಿಗೆ ಬಾಕ್ಸ್ പെട്ടി ബോക്സ് পেটি বাক্স কার্টন ପେଟି ବାକ୍ସ পেটী বাকচ").split()}
_VAGUE = [norm(p) for p in (
    "a few|few more|some more|little more|as usual|usual quantity|same as always|thoda|thodi|थोड़ा|थोड़े|थोड़ी|"
    "kuch|कुछ|zyada|jyada|ज्यादा|more than last|pichli baar se|hamesha jitna|કેટલાક|થોડા|थोडे|"
    "கொஞ்சம்|కొంచెం|ಸ್ವಲ್ಪ|കുറച്ച്|কিছু|ଅଳ୍ପ|অলপ").split("|")]

PACK_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(millilitre|ml|एमएल|litres?|liters?|ltr|lt|l\b|लीटर|kg|kilo|किलो|grams?|gm|g\b|ग्राम)")


def _has_box(tokens: list[str]) -> bool:
    return any(t in _BOX for t in tokens)


def _is_vague(text: str, tokens: list[str]) -> bool:
    padded = f" {' '.join(tokens)} "
    return any(f" {p} " in padded for p in _VAGUE)


_VERBS = {norm(w) for w in "bhej kar de daal dal rakh laga bhijwa bhijva dijiye भेज कर दे डाल रख लगा भिजवा".split()}


def _spoken_number(tokens: list[str]) -> float | None:
    for i, t in enumerate(tokens):
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        base = None
        if t in _FRACTIONS:
            base = _FRACTIONS[t]
        elif t in _PREFIX and (nxt in NUMBERS or nxt.isdigit()):
            base = (NUMBERS.get(nxt) or float(nxt)) + _PREFIX[t]
            nxt = tokens[i + 2] if i + 2 < len(tokens) else ""
        elif re.fullmatch(r"\d+(\.\d+)?", t):
            base = float(t)
        elif t in NUMBERS:
            # "bhej do" means "send it", not "two".
            if t in ("do", "दो") and (i == len(tokens) - 1 or (i and tokens[i - 1] in _VERBS)):
                continue
            base = NUMBERS[t]
        if base is not None:
            return base * 12 if nxt in _DOZEN else base
    return 12 if any(t in _DOZEN for t in tokens) else None


def plain_script(text: str) -> bool:
    """True when every letter is Latin or Devanagari, the scripts the number table covers well."""
    return all(c.isascii() or "\u0900" <= c <= "\u097f" or not c.isalpha() for c in text)


def parse_quantity(raw_text: str = "", qty: float | None = None, unit: str | None = None,
                   context: str = "", suggested: bool = False) -> Qty:
    """`qty`/`unit` are the LLM's reading. `raw_text` and `context` (the retailer's whole utterance)
    can veto it, so a quantity the retailer never said cannot reach the cart."""
    text = norm(raw_text)
    tokens = words(PACK_RE.sub(" ", text))
    if _has_box(tokens) or _has_box(words(unit or "")):
        return Qty("CLARIFY", reason="unit_box")
    spoken = _spoken_number(tokens)
    has_digits = any(t.isdigit() for t in tokens)
    if _is_vague(text, words(text)) and not has_digits and (spoken is None or spoken == 1):
        return Qty("CLARIFY", reason="vague_qty")
    if context:
        ctx = norm(context)
        ctx_tokens = words(PACK_RE.sub(" ", ctx))
        ctx_number = _spoken_number(ctx_tokens)
        if _is_vague(ctx, words(ctx)) and not any(t.isdigit() for t in ctx_tokens) and ctx_number in (None, 1):
            return Qty("CLARIFY", reason="vague_qty")
        # The model supplied a number the retailer never said (copied from history, say).
        if (qty is not None and not suggested and spoken is None and not has_digits and ctx_number is None
                and plain_script(ctx)):
            return Qty("CLARIFY", reason="qty_not_stated")
    dozen = any(t in _DOZEN for t in tokens)
    if dozen and spoken:
        value = spoken
    elif qty is not None:
        value = qty * 12 if norm(unit or "") in _DOZEN else qty
    else:
        value = spoken
    if value is None or value <= 0:
        return Qty("CLARIFY", reason="no_qty")
    return Qty("OK", value=int(value) if float(value).is_integer() else value)
