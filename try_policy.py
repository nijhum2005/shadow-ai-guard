import os
import re
import tempfile

import pandas as pd

import policy as p

# ---------- a small made-up world ----------
ratings = pd.DataFrame({
    "service": ["Alpha", "Beta", "Gamma", "Delta", "Echo"],
    "recommendation": ["Block", "Block", "Restrict", "Allow", "Vet first"],
    "risk_score": [80, 75, 55, 20, 90],
    "vetted": [True, True, True, True, False],
})
decisions = pd.DataFrame({"service": ["Beta"], "approved_plan": ["Beta Business"],
                          "evidence_url": [""], "notes": [""]})
services = [
    {"name": "Alpha", "domains": ["alpha.com", "alpha-api.io"]},
    {"name": "Beta", "domains": ["beta.ai"]},
    {"name": "Gamma", "domains": ["gamma.net"]},
    {"name": "Delta", "domains": ["delta.org"]},
    {"name": "Echo", "domains": ["echo.dev"]},
]
dec = p.decide(ratings, decisions).set_index("service")["decision"].to_dict()
blocks, skipped = p.domains_to_block(p.decide(ratings, decisions), services)

# ---------- the regex rule ----------
rx = re.compile(p.regex_for("chatgpt.com"))
should_match = ["chatgpt.com", "api.chatgpt.com", "a.b.chatgpt.com"]
should_not = ["notchatgpt.com", "chatgpt.com.evil.com", "chatgpt.community", "xchatgpt.com", "chatgptXcom"]

# ---------- safety rules ----------
unsafe = [{"name": "Alpha", "domains": ["google.com", "gemini.google.com", "bad domain.com",
                                         "x.com'; calc; '", "http://alpha.com", "singlelabel"]}]
ub, us = p.domains_to_block(p.decide(ratings[ratings.service == "Alpha"], p.load_decisions("nope.csv")), unsafe)

# ---------- output files ----------
with tempfile.TemporaryDirectory() as tmp:
    out = p.write_outputs(blocks, skipped, p.decide(ratings, decisions), out_dir=os.path.join(tmp, "o"))
    rules = lambda name: [l for l in open(os.path.join(out, name)).read().splitlines() if l and not l.startswith("#")]
    heads = lambda name: [l for l in open(os.path.join(out, name)).read().splitlines() if l.startswith("#")]
    files_ok = all(os.path.exists(os.path.join(out, n)) for n in
                   ("block_domains.txt", "pihole_regex.txt", "pihole_commands.txt", "policy_decisions.csv"))
    domains_txt, regex_txt, cmds_txt = rules("block_domains.txt"), rules("pihole_regex.txt"), rules("pihole_commands.txt")
    header_ok = all(len(heads(n)) == len(p.HEADER) for n in ("block_domains.txt", "pihole_regex.txt", "pihole_commands.txt"))
    saved = pd.read_csv(os.path.join(out, "policy_decisions.csv"))

checks = [
    ("Block rating and no approval gives Block", dec["Alpha"] == "Block"),
    ("an approved business plan overrides a Block rating", dec["Beta"] == "Approved"),
    ("Restrict stays Restrict and Allow stays Allow", dec["Gamma"] == "Restrict" and dec["Delta"] == "Allow"),
    ("an unrated tool says Review, never Block", dec["Echo"] == "Review"),
    ("only Block tools reach the block list", set(blocks.values()) == {"Alpha"}),
    ("an approved tool's domain is not blocked", "beta.ai" not in blocks),
    ("an unrated tool's domain is not blocked", "echo.dev" not in blocks),
    ("every domain of a Block tool is listed", set(blocks) == {"alpha.com", "alpha-api.io"}),
    ("rule matches the domain and its subdomains", all(rx.search(d) for d in should_match)),
    ("rule does not match look-alike domains", not any(rx.search(d) for d in should_not)),
    ("dots are escaped in the rule", p.regex_for("a.b") == r"(\.|^)a\.b$"),
    ("a protected apex domain is skipped, with a reason", "google.com" not in ub and any(d == "google.com" for _, d, _ in us)),
    ("a specific host under a protected domain is allowed", "gemini.google.com" in ub),
    ("odd or dangerous domain text is refused",
     not any(("'" in d or " " in d or "/" in d or ";" in d) for d in ub) and "singlelabel" not in ub),
    ("a missing decisions file means nothing is approved", p.load_decisions("nope.csv").empty),
    ("all four output files are written", files_ok),
    ("the three lists agree and are sorted", len(domains_txt) == len(regex_txt) == len(cmds_txt) == len(blocks)
        and domains_txt == sorted(domains_txt)),
    ("every command is a plain single-quoted pihole call",
     all(re.fullmatch(r"docker exec pihole pihole --regex '[^']+'", c) for c in cmds_txt)),
    ("every file starts with the warning header", header_ok),
    ("the saved decisions file lists every tool", len(saved) == 5 and set(saved["decision"]) >= {"Block", "Approved"}),
]

# ---------- the same rules on the real service list and ratings ----------
if os.path.exists("risk_factors.csv"):
    from matcher import load_services
    from risk import load_risk, score
    real = p.decide(score(load_risk()), p.load_decisions("nope.csv"))
    rb, rs = p.domains_to_block(real, load_services())
    checks += [
        ("real data: no protected domain is ever on the block list", not (set(rb) & p.PROTECTED)),
        ("real data: every rule is a valid plain domain", all(p.DOMAIN_OK.match(d) for d in rb)),
        ("real data: unrated tools are never blocked",
         not (set(rb.values()) & set(real.loc[real.decision == "Review", "service"]))),
    ]
    try:
        import make_demo_data as m
        import analytics as a
        t = m.build()
        rat = score(load_risk())
        none = p.block_impact(t["sightings"], t["detections"], t["devices"], rat, [])
        blocked = real.loc[real.decision == "Block", "service"].tolist()
        full = p.block_impact(t["sightings"], t["detections"], t["devices"], rat, blocked)
        s, d, _, _ = a.window(t["sightings"], t["detections"], 30)
        share = a.risk_summary(a.risk_table(s, d, rat))["block_share"]
        checks += [
            ("impact: blocking nothing blocks 0% of usage", none["usage_blocked"] == 0 and none["devices_affected"] == 0),
            ("impact: matches the dashboard's 'usage on tools rated Block'", abs(full["usage_blocked"] - share) < 1),
        ]
    except ImportError:
        pass

for label, ok in checks:
    print("PASS" if ok else "FAIL", "-", label)
print(f"\n{sum(ok for _, ok in checks)} of {len(checks)} passed")