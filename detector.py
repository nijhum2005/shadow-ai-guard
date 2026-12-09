import math
import re

# (name, pattern, severity)
PATTERNS = [
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "high"),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), "high"),
    ("api_key_sk", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b"), "high"),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "high"),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"), "high"),
     ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}\b"), "high"),
    ("stripe_key", re.compile(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b"), "high"),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"), "high"),
    ("db_connection_string", re.compile(
        r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|mssql|amqp)://[^\s:/@]+:[^\s@/]+@\S+"), "high"),
    ("email", re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "medium"),
]

def tfn_ok(digits):
    """Australian Tax File Number: 9 digits, weighted sum divisible by 11."""
    if len(digits) != 9:
        return False
    return sum(int(d) * w for d, w in zip(digits, (1, 4, 3, 7, 5, 8, 6, 9, 10))) % 11 == 0


def medicare_ok(digits):
    """Australian Medicare card: 10 digits, first is 2 to 6, 9th digit is a check digit."""
    if len(digits) != 10 or digits[0] not in "23456":
        return False
    return sum(int(d) * w for d, w in zip(digits[:8], (1, 3, 7, 9, 1, 3, 7, 9))) % 10 == int(digits[8])


def iban_ok(text):
    """International bank account number: move the first 4 characters to the end, then mod 97 is 1."""
    s = re.sub(r"\s", "", text).upper()
    if not 15 <= len(s) <= 34:
        return False
    moved = s[4:] + s[:4]
    return int("".join(str(int(c, 36)) for c in moved)) % 97 == 1


# (type, pattern whose group 1 is the value, check on the value, severity)
# TFN and Medicare numbers are only flagged next to their name, because a bare 9 or 10 digit
# number is far too common (order numbers, phone numbers) to flag on the checksum alone.
CHECKED = [
    ("tax_file_number", re.compile(r"(?i)\b(?:tfn|tax file (?:number|no\.?))\b[^0-9]{0,20}(\d{3}[ \-]?\d{3}[ \-]?\d{3})\b"),
     lambda v: tfn_ok(re.sub(r"\D", "", v)), "high"),
    ("medicare_number", re.compile(r"(?i)\bmedicare\b[^0-9]{0,25}(\d{4}[ \-]?\d{5}[ \-]?\d)\b"),
     lambda v: medicare_ok(re.sub(r"\D", "", v)), "high"),
    ("iban", re.compile(r"\b([A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?)\b"), iban_ok, "high"),
]

# Plain-English names, used by the policy document's "never paste" list. Every type the detector
# can report must be here (test_all.py checks this).
TYPE_LABELS = {
    "aws_access_key": "cloud access keys (AWS)",
    "github_token": "GitHub access tokens",
    "api_key_sk": "API keys such as OpenAI-style sk- keys",
    "private_key": "private keys and certificates",
    "jwt": "login tokens (JWT)",
    "slack_token": "Slack tokens",
    "stripe_key": "Stripe payment keys",
    "google_api_key": "Google API keys",
    "db_connection_string": "database connection strings with a password in them",
    "email": "personal or customer email addresses",
    "password_or_secret": "passwords and secrets",
    "credit_card": "payment card numbers",
    "tax_file_number": "Tax File Numbers",
    "medicare_number": "Medicare numbers",
    "iban": "bank account numbers (IBAN)",
    "high_entropy_string": "random-looking codes that may be keys or tokens",
}
# word like password/secret/token followed by : or = and a value
KEYWORD = r"(?:password|passwd|pwd|pw|secret|api[_\-]?key|token)"
# keyword (not glued to letters, so db_password works) then : or = then the value
PASSWORD_RE = re.compile(
    r"(?i)(?<![a-z])" + KEYWORD + r"(?![a-z])[\"'\])]*\s*[:=]\s*['\"]?([^\s'\",;()]{6,})")
# "my password is hunter2" - value must contain a digit, so "password is required" is ignored
PASSWORD_SENTENCE_RE = re.compile(
    r"(?i)\b(?:password|passcode|passwd|pin)\s+is\s*:?\s*['\"]?([^\s'\",;()]{6,})")
CARD_RE = re.compile(r"\b\d(?:[ \-]?\d){12,18}\b")
TOKEN_RE = re.compile(r"[A-Za-z0-9+/=_\-]{24,}")


def luhn_ok(number):
    digits = [int(c) for c in number if c.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def entropy(text):
    if not text:
        return 0.0
    counts = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    return -sum((c / len(text)) * math.log2(c / len(text)) for c in counts.values())


def scan(text, entropy_threshold=4.2):
    findings = []

    def overlaps(start, end):
        return any(start < f["end"] and end > f["start"] for f in findings)

    def add(kind, start, end, severity, detector):
        findings.append({"type": kind, "start": start, "end": end,
                         "severity": severity, "detector": detector})

    for kind, rx, severity in PATTERNS:
        for m in rx.finditer(text):
            if not overlaps(m.start(), m.end()):
                add(kind, m.start(), m.end(), severity, "regex")

    for rx, need_digit in ((PASSWORD_RE, False), (PASSWORD_SENTENCE_RE, True)):
        for m in rx.finditer(text):
            start, end = m.span(1)
            value = m.group(1)
            if text[end:end + 1] == "(":      # looks like a function call, not a secret
                continue
            if need_digit and not any(c.isdigit() for c in value):
                continue
            if not overlaps(start, end):
                add("password_or_secret", start, end, "high", "regex")

        # checksum types first, so digits inside an IBAN are not read as a card
    for kind, rx, check, severity in CHECKED:
        for m in rx.finditer(text):
            start, end = m.span(1)
            if check(m.group(1)) and not overlaps(start, end):
                add(kind, start, end, severity, "regex+checksum")
    for m in CARD_RE.finditer(text):
        if luhn_ok(m.group()) and not overlaps(m.start(), m.end()):
            add("credit_card", m.start(), m.end(), "high", "regex+luhn")
    for m in TOKEN_RE.finditer(text):
        if not overlaps(m.start(), m.end()) and entropy(m.group()) >= entropy_threshold:
            add("high_entropy_string", m.start(), m.end(), "medium", "entropy")

    findings.sort(key=lambda f: f["start"])
    return findings


def redact(text, findings):
    for f in sorted(findings, key=lambda f: f["start"], reverse=True):
        text = text[:f["start"]] + "[REDACTED:" + f["type"] + "]" + text[f["end"]:]
    return text