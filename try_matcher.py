from matcher import load_services, build_lookup, find_service

lookup = build_lookup(load_services())
tests = ["api.chatgpt.com", "claude.ai", "notchatgpt.com", "youtube.com",
         "chat.deepseek.com", "www.grammarly.com", "gemini.google.com",
         "mail.google.com", "google.com", "outlook.com", "copilot.microsoft.com"]

for d in tests:
    print(d, "->", find_service(d, lookup))