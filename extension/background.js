
const API_BASE = "http://127.0.0.1:8766";

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {

  // Existing text scanning — keep paste scanning working.
  if (msg.type === "scan") {
    fetch(`${API_BASE}/scan`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        text: msg.text,
        service: msg.service,
        department: msg.department
      })
    })
      .then((response) => {
        if (!response.ok) {
          throw new Error("Text scanning failed");
        }
        return response.json();
      })
      .then((data) => sendResponse({ ok: true, data }))
      .catch((error) => {
        console.error("Shadow AI Guard text scan:", error);
        sendResponse({ ok: false });
      });

    return true;
  }

  // New unified file scanning.
  if (msg.type === "scan-file") {
    fetch(`${API_BASE}/scan-file`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        filename: msg.filename,
        file_data: msg.file_data,
        service: msg.service,
        department: msg.department
      })
    })
      .then((response) => {
        if (!response.ok) {
          throw new Error("File scanning failed");
        }
        return response.json();
      })
      .then((data) => sendResponse({ ok: true, data }))
      .catch((error) => {
        console.error("Shadow AI Guard file scan:", error);
        sendResponse({ ok: false });
      });

    return true;
  }
});
