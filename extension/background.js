// Talks to the local Shadow AI Guard service. Pages never call it directly.
const API_URL = "http://127.0.0.1:8766/scan";

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type !== "scan") return;

  fetch(API_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      text: msg.text,
      service: msg.service,
      department: msg.department
    })
  })
    .then((r) => r.json())
    .then((data) => sendResponse({ ok: true, data: data }))
    .catch(() => sendResponse({ ok: false }));

  return true; // keeps the channel open for the async answer
});