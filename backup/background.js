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
    .then((r) => {
      if (!r.ok) throw new Error("Scanner request failed");
      return r.json();
    })
    .then((data) => sendResponse({ ok: true, data }))
    .catch(() => sendResponse({ ok: false }));

  return true;
});


