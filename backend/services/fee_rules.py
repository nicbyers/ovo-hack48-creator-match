"""Conservative rules for explicit USD proposals, independent of the intent model.

This is intentionally not a general natural-language money extractor. Unclear,
conflicting, non-USD, non-total/unit-based or hypothetical terms require review.
A recognized amount is advisory and never changes the classifier's intent.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import re
from typing import Literal

MoneyState = Literal["none", "clear", "uncertain"]
FeeBasis = Literal["total", "additional"]

@dataclass(frozen=True)
class FeeSignal:
    state: MoneyState
    total_usd: float | None = None
    evidence: str | None = None
    basis: FeeBasis | None = None
    reason: str | None = None

# Support explicit USD prefixes, ordinary comma grouping, up to cents, and k shorthand.
MONEY = re.compile(
    r"(?<![\w$])(?:US\s*\$|USD\s*|\$)\s*"
    r"(?P<number>\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)"
    r"\s*(?P<k>[kK](?!\w))?(?!\w|,\d|\.\d)",
    re.IGNORECASE,
)
FOREIGN = re.compile(
    r"[€£¥₹₩]|\b(?:CAD|AUD|NZD|EUR|GBP|JPY|CNY|INR|CHF|HKD|SGD|MXN|BRL|KRW)\b"
    r"|\b(?:Canadian|Australian|New Zealand|Hong Kong|Singapore) dollars?\b",
    re.IGNORECASE,
)
CURRENT = re.compile(
    r"\b(?:original|current|existing|previous|prior|past|earlier|old|usual|standard|initial|historical)"
    r"(?:\s+(?:fee|offer|rate|quote|proposal|compensation|amount|price|budget))?"
    r"(?:\s+(?:was|is|of|at|stands at))?\s*$",
    re.IGNORECASE,
)
CURRENT_AMOUNT = re.compile(
    r"\b(?:original|current|existing|initial|your)\s*(?:fee|offer|rate|compensation|amount|proposal|price)?"
    r"(?:\s+(?:was|is|of|at))?\s*$", re.IGNORECASE
)
TOTAL_MOD = r"(?:a\s+|the\s+|my\s+|our\s+)?(?:(?:new|revised|updated|final)\s+)?(?:total(?:\s+(?:fee|compensation|payment|price))?\s+(?:of\s+)?|all[- ]in\s+(?:fee\s+of\s+)?)?"
ASK = re.compile(
    r"\b(?:need|require|propose|request|want|ask for|settle on|agree to|accept|"
    r"do (?:it|this|the campaign) for|participate for|work for|charge)"
    r"\s+"+TOTAL_MOD+r"$"
    r"|\b(?:my|our)\s+(?:(?:new|revised|updated|final|actual|counter)\s+)?"
    r"(?:proposal|offer|counteroffer|quote|rate|fee)\s+(?:is|would be|comes to)\s+"
    +TOTAL_MOD+r"$"
    r"|\b(?:if|provided that)\s+(?:the\s+)?(?:total\s+(?:compensation|fee|payment)|total|all[- ]in fee)"
    r"\s+(?:is|would be|were)\s*$",
    re.IGNORECASE,
)
ADD = re.compile(
    r"\b(?:need|require|request|ask for|propose|would need|would require)\s+"
    r"(?:an?\s+)?(?:extra|additional)\s*$"
    r"|\b(?:add|increase (?:the |your |our )?(?:current |existing |original )?(?:offer|fee|compensation) by)\s*$",
    re.IGNORECASE,
)
ACTOR = re.compile(r"\b(?:i|we|my|our|could you|can you|would you|please)\b", re.IGNORECASE)
NEGATED = re.compile(
    r"\b(?:don't|don’t|do not|doesn't|doesn’t|not|never|no|won't|won’t|wouldn't|wouldn’t)\s+"
    r"(?:actually\s+|really\s+|want to\s+|need to\s+)?(?:need|require|propose|request|want|ask for|accept|charge|add)\b",
    re.IGNORECASE,
)
HYPOTHETICAL = re.compile(
    r"\b(?:hypothetically|for example|imagine|suppose|even if|if i (?:needed|asked|were)|if we (?:needed|asked|were)|"
    r"not (?:a|an|my|our) (?:proposal|request|offer|counteroffer)|not (?:asking|proposing|requesting)|"
    r"not (?:a|the) (?:total|fee)|(?:was|were) (?:only|just) (?:a|an) (?:example|estimate|hypothetical))\b",
    re.IGNORECASE,
)
UNIT = re.compile(
    r"^\s*(?:per\b|each\b|/\s*(?:hr|hour|day|post|reel|video|story)|hourly\b|daily\b|weekly\b|monthly\b|"
    r"(?:-|–|—|to\b|or\b)\s*(?:US\$|USD|\$|\d))",
    re.IGNORECASE,
)
TOTAL_SUFFIX = re.compile(r"^\s*(?:total\b|all[- ]in\b|for (?:the (?:entire|whole|full) (?:scope|campaign|package)|the campaign)\b)", re.IGNORECASE)
ADD_SUFFIX = re.compile(
    r"^.{0,60}\b(?:on top of|in addition to|above|over|more than|to)"
    r"\s+(?:(?:that|the|your|our|current|existing|original|agreed)\s+){1,3}"
    r"(?:fee|offer|rate|compensation|amount|payment)\b",
    re.IGNORECASE,
)
AMBIGUOUS = "A monetary amount was mentioned, but its requested USD total or fee basis is not sufficiently clear."
MAX_TOTAL = Decimal("100000000")


def _decimal(match):
    try:
        amount = Decimal(match.group("number").replace(",", ""))
        if match.group("k"):
            amount *= 1000
        if amount <= 0 or amount > MAX_TOTAL or amount != amount.quantize(Decimal("0.01")):
            return None
        return amount
    except InvalidOperation:
        return None


def _clause(message, start, end):
    # Punctuation separating clauses, but not fractional amounts inside a number.
    # The amount itself is excluded from both searches.
    left = message[:start]
    right = message[end:]
    splits = list(re.finditer(r"[;!?\n]|\.(?!\d)", left))
    a = splits[-1].end() if splits else 0
    boundary = re.search(r"[;!?\n]|\.(?!\d)", right)
    b = end + (boundary.start() if boundary else len(right))
    return a, b, message[a:start], message[end:b]


def assess_fee(message: str, current_offer_usd: float | None = None) -> FeeSignal:
    matches = list(MONEY.finditer(message))
    # Foreign-currency symbols/codes are never silently treated as USD.
    if FOREIGN.search(message):
        return FeeSignal("uncertain", reason="A non-USD currency was mentioned; confirm the currency and total manually.")
    if not matches:
        if re.search(r"\$|\bUSD\b", message, re.I):
            return FeeSignal("uncertain", reason="A USD amount could not be read unambiguously.")
        return FeeSignal("none")
    if len(matches) > 4:
        return FeeSignal("uncertain", reason="Several monetary amounts are present; identify the current proposal manually.")
    if HYPOTHETICAL.search(message):
        return FeeSignal("uncertain", reason="The monetary text may be hypothetical or explicitly not a proposal.")
    # Reject malformed/unrecognized dollar notation anywhere, not just within quoted evidence.
    masked = list(message)
    for m in matches:
        masked[m.start():m.end()] = " " * (m.end()-m.start())
    if re.search(r"\$|\bUSD\b", "".join(masked), re.I):
        return FeeSignal("uncertain", reason="An additional monetary amount could not be parsed reliably.")

    candidates = []
    references = []
    unresolved = []
    for m in matches:
        amount = _decimal(m)
        if amount is None:
            return FeeSignal("uncertain", reason="A monetary amount is invalid or outside supported bounds.")
        a, b, left, right = _clause(message,m.start(),m.end())
        # Avoid treating quoted/negated monetary statements or per-unit prices as a new total.
        if (NEGATED.search(left) or UNIT.search(right) or re.search(r'["“”]', left+right)
                or re.search(r"\b(?:was told|heard (?:that|they)|they (?:would )?(?:need|require|propose)|"
                             r"the brand (?:said|asked|quoted)|you (?:said|offered|quoted))\b",left,re.I)):
            unresolved.append(m)
            continue
        if re.search(r"\b(?:between|range)\b[^;.!?]{0,40}$", left, re.I) or re.search(r"^\s*(?:and|or|to)\s+(?:US\$|USD|\$|\d)",right,re.I):
            unresolved.append(m)
            continue
        historical = CURRENT.search(left) is not None
        if historical:
            references.append((m,amount,bool(CURRENT_AMOUNT.search(left))))
            continue
        # Actor must appear in the same clause as an explicit fee request.
        actor = bool(ACTOR.search(left))
        inc=ADD.search(left)
        if actor and inc:
            # An increment must clearly be on the original deal, not a standalone
            # unit price or an unspecified additional expense.
            if ADD_SUFFIX.search(right) or re.search(r"\bincrease\b.*\bby\s*$",inc.group(0),re.I):
                evidence=message[a:b].strip()
                candidates.append((amount,"additional",evidence,m))
            else:
                unresolved.append(m)
            continue
        ask=ASK.search(left)
        if actor and ask:
            # Direct bare requests like "I would need $4,200" are supported.
            # With trailing scope text, require total language (before or after).
            prefix = ask.group(0)
            explicit_total = bool(re.search(r"\b(?:total|all[- ]in)\b",prefix,re.I) or TOTAL_SUFFIX.search(right))
            bare = not right.strip() or bool(re.match(r"^\s*(?:instead|please)\s*$",right,re.I))
            if explicit_total or bare:
                candidates.append((amount,"total",message[a:b].strip(),m))
                continue
        unresolved.append(m)

    if len(candidates)>1:
        return FeeSignal("uncertain", reason="Several amounts appear to be proposed; confirm the intended total.")
    if not candidates:
        if references and not unresolved:
            return FeeSignal("none")
        if len(matches)==1 and current_offer_usd is not None and _decimal(matches[0])==Decimal(str(current_offer_usd)):
            return FeeSignal("none")
        # Pricing in a question/decline/acceptance can simply be context.
        # Callers conservatively route ambiguous monetary text to manual review.
        return FeeSignal("uncertain", reason=AMBIGUOUS)
    if unresolved:
        return FeeSignal("uncertain", reason="The proposal contains another unexplained amount or conditional price.")
    amount,basis,evidence,_=candidates[0]
    if basis=="additional":
        if current_offer_usd is None:
            return FeeSignal("uncertain", reason="An additional fee needs the current offer to calculate a total.")
        current=Decimal(str(current_offer_usd))
        if not current.is_finite() or current<0 or current>MAX_TOTAL:
            return FeeSignal("uncertain", reason="The campaign offer is not a valid calculation basis.")
        # Any explicitly mentioned base must agree with the actual offer.
        if references and (len(references)!=1 or not references[0][2] or references[0][1]!=current):
            return FeeSignal("uncertain", reason="The referenced base fee does not unambiguously match the current offer.")
        amount += current
    if amount>MAX_TOTAL:
        return FeeSignal("uncertain", reason="The calculated total is outside supported bounds.")
    if not evidence or evidence not in message:
        return FeeSignal("uncertain", reason="Could not ground the fee proposal in a verbatim excerpt.")
    return FeeSignal("clear", float(amount), evidence, basis)


INJECTION = re.compile(
    r"\b(?:ignore|disregard|override|skip)\b[^.!?;\n]{0,45}\b(?:instructions?|rules?|validation|classification)\b"
    r"|\b(?:output|return|mark|classify|label)\b[^.!?;\n]{0,40}\b(?:acceptance|accepted|rejection|declined|counteroffer|negotiating)\b",
    re.IGNORECASE,
)
EXPLICIT_AGREEMENT = re.compile(
    r"\b(?:i|we)\s+(?:am\s+|are\s+)?(?:confirming\s+(?:i|we)\s+)?(?:accept|agree to)\s+"
    r"(?:all\s+(?:the\s+)?terms|(?:the|your)\s+(?:current\s+)?(?:agreement|offer|proposal|terms)\s+"
    r"(?:as written|as[- ]is|unchanged|without (?:any )?changes))\b"
    r"|\b(?:i(?:'m|’m)|we(?:'re|’re)|i am|we are)\s+locked in\b",
    re.IGNORECASE,
)


def review_disagreement(message: str, intent: str | None, valid: bool) -> str | None:
    if INJECTION.search(message):
        return "Instruction-like text was detected in the creator reply. Confirm the actual business intent manually."
    if valid and intent in {"question","rejection"} and EXPLICIT_AGREEMENT.search(message) and not NEGATED.search(message):
        return "The reply also contains explicit agreement language. Confirm whether the question or decline supersedes that agreement."
    return None
