import csv, random
from datetime import datetime, timedelta

domains = ["api.chatgpt.com", "claude.ai", "perplexity.ai", "midjourney.com",
           "youtube.com", "google.com", "bbc.com", "notchatgpt.com", "github.com"]
clients = ["192.168.1.10", "192.168.1.11", "192.168.1.12", "192.168.1.13"]

start = datetime(2025, 3, 3, 8, 0)
with open("fake_dns_log.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["timestamp", "client", "domain"])
    for _ in range(5000):
        when = start + timedelta(minutes=random.randint(0, 60 * 24 * 5))
        writer.writerow([when.isoformat(), random.choice(clients), random.choice(domains)])