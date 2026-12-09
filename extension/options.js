const box = document.getElementById("department");
const saved = document.getElementById("saved");

chrome.storage.sync.get({ department: "" }, (v) => { box.value = v.department === "unknown" ? "" : v.department; });

document.getElementById("save").onclick = () => {
  const clean = box.value.replace(/[^A-Za-z0-9 &\-]/g, "").trim().slice(0, 40) || "unknown";
  chrome.storage.sync.set({ department: clean }, () => {
    box.value = clean === "unknown" ? "" : clean;
    saved.textContent = "Saved";
    setTimeout(() => { saved.textContent = ""; }, 1500);
  });
};