from detector import scan

# Fake secrets built from pieces, so no file contains a real-looking key
AWS = "AKIA" + "IOSFODNN7EXAMPLE"
GH = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
SK = "sk-" + "proj-Abc123XyzFakeFakeFake987"
RAND = "q8Zk2Lw9Xp4Rt7Vb3Nc6Hy1Jd5Fg0"
JWT = "eyJhbGciOiJI" + "." + "eyJzdWIiOiIxMjM0NTY3" + "." + "SflKxwRJSMeKKF2QT4fw"
AWS_SECRET = "wJalrXUtnFEMI/K7MDENG/" + "bPxRfiCYEXAMPLEKEY"

# (label, text, set of types that SHOULD be found)
SAMPLES = [
    # --- should be flagged ---
    ("aws key", "My AWS key is " + AWS, {"aws_access_key"}),
    ("aws key in config", "aws_access_key_id = " + AWS, {"aws_access_key"}),
    ("github token", "export GITHUB_TOKEN=" + GH, {"github_token"}),
    ("openai style key", "Here is my api key " + SK, {"api_key_sk"}),
    ("jwt", "Authorization: Bearer " + JWT, {"jwt"}),
    ("private key header", "-----BEGIN RSA PRIVATE KEY-----", {"private_key"}),
    ("password colon", "password: Sup3rSecret99", {"password_or_secret"}),
    ("password equals", "db_password = hunter2secret", {"password_or_secret"}),
    ("password in quotes", 'config["secret"] = "abc12345xyz"', {"password_or_secret"}),
    ("password in sentence", "my password is hunter2secret please help", {"password_or_secret"}),
    ("email", "email me at jane.doe@school.edu.au", {"email"}),
    ("two emails", "cc bob@clinic.org and amy@ngo.org.au", {"email"}),
    ("card spaces", "my card is 4111 1111 1111 1111", {"credit_card"}),
    ("card dashes", "card 4111-1111-1111-1111 exp 12/29", {"credit_card"}),
    ("card plain", "pay with 4111111111111111 today", {"credit_card"}),
    ("random token", "the code is " + RAND, {"high_entropy_string"}),
    ("aws secret key", "aws_secret " + AWS_SECRET, {"high_entropy_string"}),
    ("mixed", "user jane@school.edu.au pw = Winter2025x card 4111 1111 1111 1111",
     {"email", "password_or_secret", "credit_card"}),
    # --- should NOT be flagged ---
    ("normal question", "Can you summarise this article about climate change?", set()),
    ("meeting note", "Our meeting is at 3pm on Tuesday in room 204.", set()),
    ("order number", "The order number is 4521 and the total is 129.50", set()),
    ("url", "see https://example.com/documentation/getting-started", set()),
    ("code snippet", "Please fix this: def add(a, b): return a + b", set()),
    ("phone number", "call the office on 03 9123 4567", set()),
    ("long number not a card", "reference 1234567890123456", set()),
    ("version string", "upgrade to version 3.12.4-rc1 before Friday", set()),
    ("git commit hash", "revert commit 9fceb02d0ae598e95dc970b74767f19372d61af8", set()),
    ("uuid", "request id 123e4567-e89b-12d3-a456-426614174000 failed", set()),
    ("long identifier", "rename getUserAccountPreferencesFromDatabase to load", set()),
    ("file path", r"open C:\Users\student\Documents\Projects\AssignmentTwoFinalDraft.docx", set()),
    ("password policy", "the password must be at least 8 characters", set()),
    ("token talk", "what is a token in machine learning", set()),
    ("hyphenated words", "state-of-the-art-machine-learning-based-classification-system", set()),
    ("email word only", "please send an email to the team about the update", set()),
    ("dates and money", "Invoice 2025-03-14 for $4,250.00 due 2025-04-14", set()),
    ("code with equals", "x = 1\ny = x + 2\nprint(y)", set()),
    ("secret word casual", "it was a secret between friends", set()),
    ("password is required", "the password is required to log in", set()),
    ("token is invalid", "your token is invalid, please retry", set()),
    ("code reads password", "password = get_password()", set()),
    ("code reads input", "pw = input('Enter your password: ')", set()),
    ("variable named token", "token = tokenizer.encode(text)", set()),
    ("secret in docs", "set the secret in the settings page", set()),
]

types = sorted({t for _, _, e in SAMPLES for t in e} | {"high_entropy_string"})
tp = {t: 0 for t in types}; fp = {t: 0 for t in types}; fn = {t: 0 for t in types}
misses, false_alarms = [], []
clean_total = clean_flagged = 0

for label, text, expected in SAMPLES:
    found = {f["type"] for f in scan(text)}
    for t in types:
        if t in expected and t in found: tp[t] += 1
        elif t in found and t not in expected: fp[t] += 1
        elif t in expected and t not in found: fn[t] += 1
    if expected - found: misses.append((label, sorted(expected - found)))
    if found - expected: false_alarms.append((label, sorted(found - expected)))
    if not expected:
        clean_total += 1
        clean_flagged += bool(found)

print(f"{'type':22} {'TP':>3} {'FP':>3} {'FN':>3} {'precision':>10} {'recall':>8}")
for t in types:
    p = tp[t] / (tp[t] + fp[t]) if tp[t] + fp[t] else float('nan')
    r = tp[t] / (tp[t] + fn[t]) if tp[t] + fn[t] else float('nan')
    print(f"{t:22} {tp[t]:3} {fp[t]:3} {fn[t]:3} {p:10.2f} {r:8.2f}")

TP, FP, FN = sum(tp.values()), sum(fp.values()), sum(fn.values())
print(f"\nOVERALL precision {TP/(TP+FP):.2f}  recall {TP/(TP+FN):.2f}")
print(f"False-alarm rate on clean text: {clean_flagged}/{clean_total} = {clean_flagged/clean_total:.0%}")
print("\nMissed (should have been found):")
for m in misses: print("  ", m)
print("False alarms (should not have been flagged):")
for f in false_alarms: print("  ", f)