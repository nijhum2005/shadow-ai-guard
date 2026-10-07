import yaml

def load_services(path="ai_services.yaml"):
    with open(path) as f:
        return yaml.safe_load(f)

def build_lookup(services):
    lookup = {}
    for service in services:
        for domain in service["domains"]:
            lookup[domain] = service["name"]
    return lookup

def find_service(domain, lookup):
    domain = domain.strip().lower().rstrip(".")
    parts = domain.split(".")
    # Try api.chatgpt.com, then chatgpt.com
    for i in range(len(parts) - 1):
        candidate = ".".join(parts[i:])
        if candidate in lookup:
            return lookup[candidate]
    return None