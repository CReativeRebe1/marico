"""Resolve what a retailer called a product to a SKU, or say why it is ambiguous."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from app.data.loader import Product, Repo
from app.domain.quantity import PACK_RE, norm, words


@dataclass
class Resolution:
    status: str                       # OK | AMBIGUOUS | NOT_FOUND
    sku: str | None = None
    qty: float | None = None          # set when a volume was converted into packs
    candidates: list[str] = field(default_factory=list)
    reason: str | None = None


# Most specific family first: the first family that matches wins.
FAMILIES: list[tuple[str, list[str]]] = [
    ("P011", "masala oats|masala|मसाला ओट्स|मसाला"),
    ("P004", "jasmine|chameli|चमेली|जैस्मिन|jasmin"),
    ("P005", "aloe|aloevera|एलोवेरा|एलो"),
    ("P016", "hair cream|cream|क्रीम"),
    ("P017 P018", "nihar|निहार|નિહાર|நிஹார்|నిహార్|ನಿಹಾರ್|നിഹാർ|নিহার|ନିହାର"),
    ("P014", "gel|जेल|hair gel"),
    ("P015", "deo|deodorant|डियो|डिओ"),
    ("P019", "honey|shahad|शहद|मध|தேன்|తేనె|ಜೇನು|തേൻ|মধু|ମହୁ"),
    ("P020", "peanut|peanut butter|पीनट"),
    ("P009 P010", "oats|ओट्स|ओट|ઓટ્સ|ஓட்ஸ்|ఓట్స్|ಓಟ್ಸ್|ഓട്സ്|ওটস"),
    ("P008", "active|एक्टिव"),
    ("P006 P007", "gold|गोल्ड|ગોલ્ડ|கோல்ட்|గోల్డ్|ಗೋಲ್ಡ್|ഗോൾഡ്|গোল্ড"),
    ("P012 P013", "livon|serum|लिवॉन|लिवोन|सीरम|લિવોન|லிவான்|లివాన్"),
    ("P004 P005", "advansed|advanced|एडवांस्ड"),
    ("P014 P015", "set wet|setwet|सेट वेट"),
    ("P001 P002 P003", "parachute|पैराशूट|पेराशूट|पॅराशूट|પેરાશૂટ|பாராசூட்|పారాచూట్|ಪ್ಯಾರಾಚೂಟ್|പാരച്യൂട്ട്|প্যারাশুট|ପାରାଶୁଟ|পেৰাশ্বুট"),
    ("P006 P007 P008", "saffola|सफोला|सफ़ोला|સફોલા|சஃபோலா|సఫోలా|ಸಫೋಲಾ|സഫോള|সাফোলা|ସଫୋଲା"),
    ("P001 P002 P003 P017 P018", "coconut oil|nariyal|nariyal tel|नारियल"),
]
_SMALL = {norm(w) for w in "small chhota chota chhoti choti छोटा छोटी छोटे लहान નાની நானா சின்ன చిన్న ಸಣ್ಣ ചെറിയ ছোট ସାନ সৰু".split()}
_BIG = {norm(w) for w in "big large bada badi बड़ा बड़ी बड़े मोठा મોટી பெரிய పెద్ద ದೊಡ್ಡ വലിയ বড় ବଡ ডাঙৰ".split()}


def pack_amount(text: str) -> tuple[float, str] | None:
    """('500 ml') -> (500, 'ml'); litres and kilos are converted to ml and g."""
    m = PACK_RE.search(norm(text))
    if not m:
        return None
    n, u = float(m.group(1)), m.group(2)
    if u in ("ml", "millilitre", "एमएल"):
        return n, "ml"
    if u.startswith(("l", "लीटर")):
        return n * 1000, "ml"
    if u.startswith(("k", "किलो")):
        return n * 1000, "g"
    return n, "g"


def _matches(text: str, tokens: list[str], alias: str) -> bool:
    alias = norm(alias)
    if f" {alias} " in f" {' '.join(tokens)} ":
        return True
    if not alias.isascii() or len(alias) < 5 or " " in alias:
        return False
    return any(len(t) >= 5 and fuzz.ratio(t, alias) >= (66 if len(alias) >= 8 else 75) for t in tokens)


def family_of(repo: Repo, text: str) -> list[str]:
    tokens = words(text)
    for skus, aliases in FAMILIES:
        if any(_matches(text, tokens, a) for a in aliases.split("|")):
            found = skus.split()
            # "Parachute small bottle" can also mean the 200 ml Advansed variants.
            if found == ["P001", "P002", "P003"] and set(tokens) & _SMALL:
                found = found + ["P004", "P005"]
            return found
    return []


_OIL_WORDS = {norm(w) for w in "oil tel तेल".split()}
_BRAND_FAMILIES = {"P001 P002 P003": "Parachute", "P006 P007 P008": "Saffola"}


def mentioned(repo: Repo, text: str) -> set[str]:
    """Every SKU the text could be talking about. Deliberately generous."""
    tokens = words(text)
    found: set[str] = set()
    for skus, aliases in FAMILIES:
        if any(_matches(text, tokens, a) for a in aliases.split("|")):
            found |= set(skus.split())
            brand = _BRAND_FAMILIES.get(skus)
            found |= {p.sku for p in repo.products.values() if p.brand == brand}
    if set(tokens) & _OIL_WORDS:
        found |= {p.sku for p in repo.products.values() if "oil" in p.category.lower()}
    mrp = _mrp_mention(repo, text)
    found |= {p.sku for p in repo.products.values() if p.mrp == mrp}
    for sku, colours in repo.colours.items():
        if set(tokens) & {norm(c) for c in colours}:
            found.add(sku)
    return found


def _mrp_mention(repo: Repo, text: str) -> float | None:
    t = norm(text)
    mrps = {p.mrp for p in repo.products.values()}
    for m in re.finditer(r"(?:₹|rs\.?|mrp)\s*(\d+)|(\d+)\s*(?:wala|wali|wale|वाला|वाली|वाले|rupees?|rupaye|रुपये|रुपए)", t):
        n = float(m.group(1) or m.group(2))
        if n in mrps:
            return n
    return None


def resolve(repo: Repo, product_text: str, history: set[str], qty: float | None = None,
            unit: str | None = None) -> Resolution:
    text = (product_text or "").strip()
    if text.upper() in repo.products:
        return Resolution("OK", text.upper())
    tokens = words(text)
    cands = family_of(repo, text)
    mrp = _mrp_mention(repo, text)
    if mrp is not None:
        by_mrp = [s for s in (cands or repo.products) if repo.products[s].mrp == mrp]
        cands = by_mrp or cands
    if not cands:
        colour = [s for s, cs in repo.colours.items() if set(tokens) & {norm(c) for c in cs}]
        if not colour:
            return Resolution("NOT_FOUND")
        cands = colour

    volume = qty if qty and norm(unit or "") in ("litre", "litres", "liter", "liters", "l", "ltr", "लीटर") else None
    size = pack_amount(text)
    if size:
        by_size = [s for s in cands if pack_amount(repo.products[s].pack) == size]
        if by_size and not volume:
            cands = by_size
        elif volume is None and size[1] == "ml" and qty is None:
            volume = size[0] / 1000      # "10 litre Saffola Gold": no such pack, so it is a total volume
        elif not by_size and volume is None:
            return Resolution("AMBIGUOUS", candidates=cands, reason="no_such_pack")
        elif by_size:
            cands = by_size              # "1 litre wala, 10 litre"

    colour = [s for s in cands if set(tokens) & {norm(c) for c in repo.colours.get(s, [])}]
    cands = colour or cands

    if volume:
        packs = {}
        for s in cands:
            amount = pack_amount(repo.products[s].pack)
            if amount and amount[1] == "ml":
                count = volume * 1000 / amount[0]
                if count >= 1 and count.is_integer():
                    packs[s] = int(count)
        if not packs:
            return Resolution("AMBIGUOUS", candidates=cands, reason="volume_not_divisible")
        picked = _by_history(list(packs), history)
        if picked:
            return Resolution("OK", picked, qty=packs[picked])
        return Resolution("AMBIGUOUS", candidates=list(packs), reason="pack_for_volume")

    if len(cands) > 1 and set(tokens) & (_SMALL | _BIG):
        sizes = {s: (pack_amount(repo.products[s].pack) or (0, ""))[0] for s in cands}
        pivot = min(sizes.values()) if set(tokens) & _SMALL else max(sizes.values())
        cands = [s for s in cands if sizes[s] == pivot]
    if len(cands) == 1:
        return Resolution("OK", cands[0])
    picked = _by_history(cands, history)
    if picked:
        return Resolution("OK", picked)
    return Resolution("AMBIGUOUS", candidates=cands, reason="sku_ambiguous")


def _by_history(cands: list[str], history: set[str]) -> str | None:
    if len(cands) == 1:
        return cands[0]
    bought = [s for s in cands if s in history]
    return bought[0] if len(bought) == 1 else None


def alternatives(repo: Repo, sku: str, distributor_id: str, limit: int = 2) -> list[Product]:
    """In-stock substitutes: same product in another pack first, then same category, then brand."""
    p = repo.products[sku]
    scored = []
    for other in repo.products.values():
        if other.sku == sku or repo.stock_of(distributor_id, other.sku) <= 0:
            continue
        score = 3 * (other.name == p.name) + 2 * (other.category == p.category) + (other.brand == p.brand)
        if score:
            scored.append((-score, abs(other.price - p.price), other.sku, other))
    return [x[3] for x in sorted(scored)[:limit]]
