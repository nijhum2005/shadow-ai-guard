import math
import re

# (name, pattern, severity)
PATTERNS = [
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "high"),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), "high"),
    ("api_key_sk", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b"), "high"),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "high"),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"), "high"),
    ("email", re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "medium"),
]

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