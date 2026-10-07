import csv, random
from datetime import datetime, timedelta

domains = ["api.chatgpt.com", "chatgpt.com", "claude.ai", "perplexity.ai", "midjourney.com",
           "youtube.com", "google.com", "bbc.com", "notchatgpt.com", "github.com",
           "chat.deepseek.com", "www.grammarly.com", "cursor.com", "gemini.google.com", "elevenlabs.io"]
domain_weights = [10, 6, 5, 2, 1, 30, 30, 10, 1, 8,
                  3, 4, 2, 3, 1]

clients = ["192.168.1.10", "192.168.1.11", "192.168.1.12", "192.168.1.13"]
client_weights = [5, 3, 1, 1]   # some devices use the internet more than others

# How busy each hour of the day is (0 = midnight ... 23 = 11pm)
hour_weights = [1, 1, 1, 1, 1, 1, 2, 5, 12, 18, 20, 18,
                14, 18, 20, 18, 14, 8, 4, 3, 2, 2, 1, 1]

# Services that only appear later (domain -> first day they can show up)
late_arrivals = {"cursor.com": 8, "elevenlabs.io": 10}

start = datetime(2025, 3, 3)    # a Monday
rows = []
while len(rows) < 6000:
    day_number = random.randint(0, 13)                    # two weeks
    day = start + timedelta(days=day_number)
    if day.weekday() >= 5 and random.random() < 0.9:      # weekends are quiet
        continue
    hour = random.choices(range(24), weights=hour_weights)[0]
    when = day + timedelta(hours=hour, minutes=random.randint(0, 59))
    client = random.choices(clients, weights=client_weights)[0]
    domain = random.choices(domains, weights=domain_weights)[0]
    if day_number < late_arrivals.get(domain, 0):         # not adopted yet
        continue
    rows.append((when.isoformat(), client, domain))

rows.sort()
with open("fake_dns_log.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["timestamp", "client", "domain"])
    writer.writerows(rows)

print("Created fake_dns_log.csv with", len(rows), "rows")