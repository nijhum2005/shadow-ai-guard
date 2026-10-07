from matcher import load_services, build_lookup, find_service

lookup = build_lookup(load_services())
for d in ["api.chatgpt.com", "claude.ai", "notchatgpt.com", "youtube.com"]:
    print(d, "->", find_service(d, lookup))