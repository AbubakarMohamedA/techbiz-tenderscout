"""The words that say how a bid is submitted (§8.3.4, §13.7). Made from the analysed build tenders and
the fixtures of `tests/submission/`; a new wording is a new rule and a test (ADR 0026)."""

from __future__ import annotations

import re


def rule(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


# The channel.
NO_ELECTRONIC = rule(
    r"\b(?:shall|will|may|can)\s+not\s+(?:have\s+the\s+option\s+of\s+)?submit\w*\b[^.]{0,60}"
    r"\belectronic"
    r"|\belectronic\w*\s+(?:procurement\s+system|submissions?|tenders?|bids?|proposals?)\s+"
    r"(?:shall|will|is|are)\s+not\s+(?:be\s+)?(?:used|allowed|permitted|accepted)"
    r"|\bnot\s+(?:be\s+)?(?:allowed|permitted|accepted)\s+electronically"
)
EGP = rule(
    r"\b(?:submit\w*|upload\w*)\b[^.]{0,80}?\b(?:e-?gp|egpkenya|online)\b"
    r"|\b(?:submit\w*|upload\w*)\b[^.]{0,80}?\belectronic\s+(?:government\s+)?procurement\s+"
    r"(?:system|portal)"
)
EMAIL = rule(
    r"\b(?:submit\w*|sent|send|emailed)\b[^.]{0,40}?\b(?:by|via|through)\s+e-?mail\b"
    r"|\bsubmit\w*\b[^.]{0,40}?\bto\s+[\w.+-]+@"
)
# Sentences about something else than delivering the bid, e.g. the contract's notices clause.
NOT_A_BID = rule(
    r"clarificat|particulars|enquir|quer(?:y|ies)|notif|complain|\bany\s+notice\b|\bnotices\b"
)
HARD_COPY = rule(r"\b(?:hard|physical|printed|paper)\s+cop(?:y|ies)\b")
DELIVERY = rule(
    r"\b(?:deposited|placed|dropped|delivered|submitted)\s+(?:in(?:to)?|at|to)\s+(?:the\s+)?"
    r"(?:[\w’']+\s+){0,3}tender\s+box"
    r"|\bhand[\s-]*deliver"
)
# PPRA's invitation says "delivered to the address below" even for tenders on e-GP (T20), so this
# counts only for a tender that is not on e-GP.
DELIVERY_WEAK = rule(
    r"\bdelivered\s+(?:by\s+hand\s+)?to\s+(?:the\s+)?(?:address|office)"
)
NEGATED = rule(r"\b(?:not|no)\b[^.]{0,30}$|\bnot\s+(?:be\s+)?required\b")

# Where to deliver, and where the tenders are opened.
TAIL = rule(
    r"[,;:]?\s+(?:addressed\b|so\s+as\b|on\s+or\s+before\b|before\b|not\s+later\b|"
    r"no\s+later\b|by\s+the\b|by\s+\d|and\s+(?:shall|must|should|will)\b|in\s+the\s+presence\b)"
)
VENUES = (
    rule(
        r"\b(?:deposited|placed|dropped|delivered|submitted)\s+(?:in(?:to)?|at|to)\s+(?:the\s+)?"
        r"(?P<v>(?:[\w’']+\s+){0,3}tender\s+box\b[^;]*)"
    ),
    rule(
        r"\b(?:hand[\s-]*delivered|deliver(?:ed)?\s+by\s+hand)\s+to\s*:?\s*(?P<v>[^;]+)"
    ),
    rule(r"\bdelivered\s+(?:by\s+hand\s+)?to\s*:?\s*(?P<v>(?!the\s+address\b)[^;]+)"),
    # A data sheet's block: "For Proposal submission purposes only, the Purchaser's address is: ..."
    rule(
        r"\bsubmission\b[^.:]{0,60}\baddress\s+is\s*:\s*(?:attention\s*:\s*)?(?P<v>[^;]{5,})"
    ),
)
DANGLING_LABEL = re.compile(r"\s+[\w/]+:$")  # "... City:" where the cut fell
NEXT_CLAUSE = re.compile(r"\s+(?:ITP|ITT|ITB|ITC|PDS|BDS|TDS)\s+\d")
PLACE = rule(
    r"\b(?:office|offices|floor|building|house|hall|room|block|centre|center|tower|"
    r"plaza|headquarters|reception|registry)\b"
)
OPENING = rule(
    r"\bopen(?:ed|ing)\b.{0,200}?\b(?:at|in|on)\s+"
    r"(?P<v>(?:(?!\b(?:at|in|on)\s)[^.;]){0,80}?\b(?:boardroom|board\s+room|hall|conference\s+room|"
    r"room|office|offices)\b[^.;]{0,60})"
)
OPENING_PLACE = rule(r"\b(?:boardroom|board\s+room|hall|room|office|offices)\b")
OPENING_TAIL = rule(r"\s+(?:on|at|immediately|after|from|by|in\s+the\s+presence)\b")

# Copies, envelopes, labels and format.
_NUMBER = (
    r"(?P<n>one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s*(?:\(\d+\)\s*)?"
)
ORIGINALS = rule(_NUMBER + r"originals?\b")
COPIES = rule(
    _NUMBER + r"(?:hard\s+|additional\s+|further\s+|identical\s+)?cop(?:y|ies)\b"
)
COUNTED = rule(r"\boriginal\b|\bnumber\s+of\s+copies\b")
NOT_APPLICABLE = rule(
    r"not\s+applicable|shall\s+not\s+apply|\bn/a\b|certificat|licen[cs]e"
)
NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}
ENVELOPES = rule(
    r"\b(?:sealed|separate|inner|outer|plain)\s+(?:sealed\s+)?envelopes?\b"
    r"|\[separate\s+envelopes\]|\btwo[\s-]envelope"
)
DO_NOT_OPEN = rule(r"\bdo\s+not\s+open\s+before\b[\s:]*(?P<v>[^”\"\]]{0,60})")
LABELLING = rule(
    r"\b(?:marked|bearing|labell?ed|inscribed)\b[^.]{0,80}\b(?:tender|reference|number|title|"
    r"name|address|warning)\b"
)
SOFT_COPY = rule(
    r"\b(?:usb|flash\s*(?:disk|drive)|soft\s+copy|cd[\s-]*rom|electronic\s+copy)\b"
)
FORMAT = rule(
    r"\bserial[iz]|\bpaginat|(?<!legally\s)(?<![\w-])bound\b(?!\s+(?:to|by|unto)\b)"
    r"|\binitial\w*\s+(?:on\s+)?(?:all|every|each)\s+pages?"
)

# Email, and file limits on any channel.
ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
SUBJECT = rule(r"\bsubject(?:\s+line)?\b[^“\"]{0,40}[“\"](?P<v>[^”\"]+)[”\"]")
FILE_LIMIT = rule(
    r"\b(?:exceed|size|maximum|limit|not\s+more\s+than|up\s+to)\b[^.]{0,60}?"
    r"\b(?P<v>\d+(?:\.\d+)?)\s*(?P<u>MB|KB|GB|megabytes?)\b"
)
