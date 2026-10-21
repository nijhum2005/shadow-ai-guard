from detector import scan, redact

# Fake secrets, built from pieces so this file never contains a real-looking key
fake_aws = "AKIA" + "IOSFODNN7EXAMPLE"
fake_github = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
fake_sk = "sk-" + "proj-Abc123XyzFakeFakeFake987"
fake_random = "q8Zk2Lw9Xp4Rt7Vb3Nc6Hy1Jd5Fg0"

tests = [
    ("aws key", "My AWS key is " + fake_aws, {"aws_access_key"}),
    ("github token", "export GITHUB_TOKEN=" + fake_github, {"github_token"}),
    ("api key", "Here is my api key " + fake_sk, {"api_key_sk"}),
    ("password", "login with password = hunter2secret", {"password_or_secret"}),
    ("email", "email me at jane.doe@school.edu.au", {"email"}),
    ("credit card", "my card is 4111 1111 1111 1111", {"credit_card"}),
    ("random string", "the code is " + fake_random, {"high_entropy_string"}),
    ("normal question", "Can you summarise this article about climate change?", set()),
    ("meeting note", "Our meeting is at 3pm on Tuesday in room 204.", set()),
    ("order number", "The order number is 4521 and the total is 129.50", set()),
    ("url", "see https://example.com/documentation/getting-started", set()),
    ("code", "Please fix this: def add(a, b): return a + b", set()),
]

passed = 0
for label, text, expected in tests:
    found = {f["type"] for f in scan(text)}
    ok = found == expected
    passed += ok
    print("PASS" if ok else "FAIL", "-", label, "| expected", sorted(expected), "| found", sorted(found))

print("\nPassed", passed, "of", len(tests))

demo = "Email jane.doe@school.edu.au, password = hunter2secret, card 4111 1111 1111 1111"
print("\nBefore:", demo)
print("After: ", redact(demo, scan(demo)))