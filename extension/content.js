// Runs inside AI tool pages. Checks pasted text before it reaches the chat box.
const DEPARTMENT = "unknown";     // change per computer or team later
const MIN_LENGTH = 8;             // tiny pastes can't hold a secret, so skip them

function insertText(target, text) {
  target.focus();
  const done = document.execCommand("insertText", false, text);
  if (!done && "value" in target) {
    target.setRangeText(text, target.selectionStart, target.selectionEnd, "end");
    target.dispatchEvent(new Event("input", { bubbles: true }));
  }
}

function showBanner(findings, onRedact, onPaste, onCancel) {
  const old = document.getElementById("sag-banner");
  if (old) old.remove();

  const host = document.createElement("div");
  host.id = "sag-banner";
  const root = host.attachShadow({ mode: "open" });

  const names = [...new Set(findings.map((f) => f.type.replace(/_/g, " ")))].join(", ");
  root.innerHTML = `
    <style>
      .box { position: fixed; top: 16px; right: 16px; z-index: 2147483647;
             width: 340px; padding: 14px; border-radius: 10px;
             background: #fff; color: #222; font: 14px/1.4 system-ui, sans-serif;
             border: 2px solid #d9534f; box-shadow: 0 6px 24px rgba(0,0,0,.25); }
      h3 { margin: 0 0 6px; font-size: 15px; color: #b02a25; }
      p { margin: 0 0 12px; }
      button { margin-right: 6px; padding: 6px 10px; border-radius: 6px;
               border: 1px solid #999; background: #f4f4f4; cursor: pointer; }
      button.main { background: #2b7a4b; border-color: #2b7a4b; color: #fff; }
    </style>
    <div class="box">
      <h3>Sensitive data detected</h3>
      <p>This text looks like it contains: <b>${names}</b>.</p>
      <button class="main" id="redact">Redact and continue</button>
      <button id="paste">Paste anyway</button>
      <button id="cancel">Cancel</button>
    </div>`;

  const close = () => host.remove();
  root.getElementById("redact").onclick = () => { close(); onRedact(); };
  root.getElementById("paste").onclick = () => { close(); onPaste(); };
  root.getElementById("cancel").onclick = () => { close(); onCancel(); };
  document.documentElement.appendChild(host);
}

document.addEventListener("paste", (event) => {
  const data = event.clipboardData;
  if (!data) return;
  if (data.files && data.files.length > 0) return;   // leave images and files alone

  const text = data.getData("text/plain");
  if (!text || text.length < MIN_LENGTH) return;     // let small pastes through untouched

  const target = event.target;
  event.preventDefault();
  event.stopPropagation();

  chrome.runtime.sendMessage(
    { type: "scan", text: text, service: location.hostname, department: DEPARTMENT },
    (response) => {
      // If the local service is off, let the paste through (fail open)
      if (chrome.runtime.lastError || !response || !response.ok) {
        insertText(target, text);
        return;
      }
      const result = response.data;
      if (!result.flagged) {
        insertText(target, text);
        return;
      }
      showBanner(
        result.findings,
        () => insertText(target, result.redacted_text),
        () => insertText(target, text),
        () => {}
      );
    }
  );
}, true);