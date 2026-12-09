// Runs inside AI tool pages. Checks pasted text before it reaches the chat box.
let DEPARTMENT = "unknown";       // set on the extension's Options page, saved in the browser
chrome.storage.sync.get({ department: "unknown" }, (v) => { DEPARTMENT = v.department || "unknown"; });
chrome.storage.onChanged.addListener((changes) => {
  if (changes.department) DEPARTMENT = changes.department.newValue || "unknown";
});

// File types we can read as plain text. PDFs and Office files are NOT checked yet.
const TEXT_TYPES = /\.(txt|csv|tsv|json|md|log|py|js|ts|java|sql|env|ini|cfg|conf|yaml|yml|xml|html|sh|ps1|toml)$/i;
const MAX_FILE_BYTES = 1000000;   // 1 MB; larger files are skipped     // change per computer or team later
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

  const names = [...new Set(findings.map(
    f => f.type.replace(/_/g, " ")
  ))].join(", ");

  root.innerHTML = `
    <style>
      .box {
        position:fixed;top:16px;right:16px;z-index:2147483647;
        width:340px;padding:14px;border-radius:10px;
        background:#fff;color:#222;font:14px/1.4 system-ui,sans-serif;
        border:2px solid #d9534f;
        box-shadow:0 6px 24px rgba(0,0,0,.25);
      }
      h3 { margin:0 0 6px;font-size:15px;color:#b02a25; }
      p { margin:0 0 12px; }
      button {
        margin-right:6px;padding:6px 10px;border-radius:6px;
        border:1px solid #999;background:#f4f4f4;cursor:pointer;
      }
      button.main { background:#2b7a4b;border-color:#2b7a4b;color:#fff; }
    </style>
    <div class="box">
      <h3>Sensitive data detected</h3>
      <p>This text looks like it contains: <b>${names}</b>.</p>
      <button class="main" id="redact">Redact and continue</button>
      <button id="paste">Paste anyway</button>
      <button id="cancel">Cancel</button>
    </div>`;

  const close = () => host.remove();

  root.getElementById("redact").onclick = () => {
    close();
    onRedact();
  };

  root.getElementById("paste").onclick = () => {
    close();
    onPaste();
  };

  root.getElementById("cancel").onclick = () => {
    close();
    onCancel();
  };

  document.documentElement.appendChild(host);
}

function showScannerUnavailableBanner(onRetry, onCancel) {
  const old = document.getElementById("sag-unavailable-banner");
  if (old) old.remove();

  const host = document.createElement("div");
  host.id = "sag-unavailable-banner";
  const root = host.attachShadow({ mode: "open" });

  const box = document.createElement("div");
  box.style.cssText = `
    position:fixed;top:16px;right:16px;z-index:2147483647;
    width:340px;padding:14px;border-radius:10px;
    background:white;color:#222;font:14px/1.4 system-ui,sans-serif;
    border:2px solid #d9534f;box-shadow:0 6px 24px rgba(0,0,0,.25);
  `;

  const heading = document.createElement("h3");
  heading.textContent = "Shadow AI Guard scanner unavailable";
  heading.style.color = "#b02a25";

  const message = document.createElement("p");
  message.textContent =
    "Your text was not pasted because it could not be scanned. Check that the local scanner is running.";

  const retry = document.createElement("button");
  retry.textContent = "Retry scan";
  retry.onclick = () => {
    host.remove();
    onRetry();
  };

  const cancel = document.createElement("button");
  cancel.textContent = "Cancel";
  cancel.onclick = () => {
    host.remove();
    onCancel();
  };

  box.append(heading, message, retry, cancel);
  root.appendChild(box);
  document.documentElement.appendChild(host);
}

function scanPaste(target, text) {
  chrome.runtime.sendMessage(
    {
      type: "scan",
      text,
      service: location.hostname,
      department: DEPARTMENT
    },
    response => {
      if (chrome.runtime.lastError || !response || !response.ok) {
        showScannerUnavailableBanner(
          () => scanPaste(target, text),
          () => {}
        );
        return;
      }

      const result = response.data;

      if (!result || !result.flagged) {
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
}

document.addEventListener("paste", event => {
  const data = event.clipboardData;
  if (!data) return;
  if (data.files && data.files.length > 0) return;

  const text = data.getData("text/plain");
  if (!text || text.length < MIN_LENGTH) return;

  const target = event.target;

  event.preventDefault();
  event.stopImmediatePropagation();

  scanPaste(target, text);
}, true);


// ---------- file uploads ----------

// ---------- file uploads: scan before the AI website receives them ----------

const approvedInputs = new WeakSet();

function showFileBanner(name, findings, onAllow, onCancel) {
  const old = document.getElementById("sag-file-banner");
  if (old) old.remove();

  const host = document.createElement("div");
  host.id = "sag-file-banner";
  const root = host.attachShadow({ mode: "open" });

  const box = document.createElement("div");
  box.style.cssText = `
    position:fixed;top:16px;right:16px;z-index:2147483647;
    width:340px;padding:14px;border-radius:10px;
    background:white;color:#222;font:14px/1.4 system-ui,sans-serif;
    border:2px solid #d9534f;box-shadow:0 6px 24px rgba(0,0,0,.25);
  `;

  const heading = document.createElement("h3");
  heading.textContent = "Sensitive data detected in file";
  heading.style.color = "#b02a25";

  const message = document.createElement("p");
  const types = [...new Set(findings.map(f => f.type.replace(/_/g, " ")))];
  message.textContent = `${name} contains: ${types.join(", ")}.`;

  const allow = document.createElement("button");
  allow.textContent = "Upload anyway";
  allow.onclick = () => {
    host.remove();
    onAllow();
  };

  const cancel = document.createElement("button");
  cancel.textContent = "Cancel upload";
  cancel.onclick = () => {
    host.remove();
    onCancel();
  };

  box.append(heading, message, allow, cancel);
  root.appendChild(box);
  document.documentElement.appendChild(host);
}

function releaseFileInput(input) {
  approvedInputs.add(input);
  input.dispatchEvent(new Event("change", { bubbles: true }));
}


  async function scanSelectedFiles(files) {
  const results = [];

  for (const file of files) {
    // Block the upload if any file cannot be scanned.
    if (!TEXT_TYPES.test(file.name)) {
      throw new Error(`Unsupported file type: ${file.name}`);
    }

    if (file.size > MAX_FILE_BYTES) {
      throw new Error(`File exceeds the 1 MB scan limit: ${file.name}`);
    }

    const text = await file.text();

    // Do not skip short files: short text can still contain sensitive data.
    if (!text.length) continue;

    const response = await new Promise((resolve, reject) => {
      chrome.runtime.sendMessage(
        {
          type: "scan",
          text,
          service: location.hostname,
          department: DEPARTMENT
        },
        result => {
          if (chrome.runtime.lastError || !result || !result.ok || !result.data) {
            reject(new Error("Local scanner unavailable"));
          } else {
            resolve(result.data);
          }
        }
      );
    });

    if (response.flagged) {
      results.push(...(response.findings || []));
    }
  }

  return results;
}

// ---------- intercept file picker uploads ----------

const scanningInputs = new WeakSet();

document.addEventListener("change", async (event) => {
  const input = event.target;

  if (!(input instanceof HTMLInputElement) || input.type !== "file") {
    return;
  }

  // Let the website receive the change event after approval.
  if (approvedInputs.has(input)) {
    approvedInputs.delete(input);
    return;
  }

  // Prevent repeated changes while a scan is running.
  if (scanningInputs.has(input)) {
    event.stopImmediatePropagation();
    return;
  }

  const files = Array.from(input.files || []);
  if (files.length === 0) return;

  // Stop the website receiving the upload before scanning.
  event.stopImmediatePropagation();
  scanningInputs.add(input);

  try {
    const findings = await scanSelectedFiles(files);

    if (findings.length > 0) {
      const fileNames = files.map(file => file.name).join(", ");

      showFileBanner(
        fileNames,
        findings,
        () => releaseFileInput(input),
        () => {
          input.value = "";
        }
      );
    } else {
      // No sensitive data found: release the upload.
      releaseFileInput(input);
    }
  } catch (error) {
    // Fail closed if the file cannot be scanned.
    input.value = "";
    alert(`Shadow AI Guard blocked the upload: ${error.message}`);
  } finally {
    scanningInputs.delete(input);
  }
}, true);
