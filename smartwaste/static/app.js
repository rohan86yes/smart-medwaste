const $ = (id) => document.getElementById(id);
const colourVar = (c) => `var(--${c})`;
const esc = (s) => String(s).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));

async function classifyBlob(blob, filename, source) {
  const fd = new FormData();
  fd.append("image", blob, filename);
  fd.append("source", source);
  $("preview").src = URL.createObjectURL(blob);
  $("result").hidden = false;
  $("resLabel").textContent = "Analysing...";
  ["resConf", "binReco", "resNote", "resWarn", "top3"].forEach((id) => ($(id).innerHTML = ""));
  const res = await fetch("/api/classify", { method: "POST", body: fd });
  const r = await res.json();
  if (!res.ok) { $("resLabel").textContent = r.error || "Error"; return; }
  if (r.sharp_safety_override) {
    $("resLabel").textContent = "Possible sharp";
    $("resConf").textContent = `Model's top guess: ${r.label} (${(r.confidence * 100).toFixed(1)}%)`;
  } else {
    $("resLabel").textContent = r.label;
    $("resConf").textContent = `Confidence ${(r.confidence * 100).toFixed(1)}%`;
  }
  $("binReco").innerHTML = `<span class="swatch" style="background:${colourVar(r.bin_colour)}"></span>
    Put in ${esc(r.bin_colour)} bin (${esc(r.bin_id)}) · ${esc(r.bin_location)}`;
  $("resNote").textContent = r.handling;
  const warns = [];
  if (r.sharp_safety_override) warns.push("Treat as a sharp until someone checks it.");
  else if (r.needs_manual_check) warns.push("Low confidence. Please check the item by hand before disposing.");
  if (r.bin_state !== "ok") warns.push(`That bin is already ${r.bin_fill_percent}% full.`);
  $("resWarn").textContent = warns.join(" ");
  $("top3").innerHTML = r.top3.map((t) => `<li>${esc(t.label)}: ${(t.confidence * 100).toFixed(1)}%</li>`).join("");
  refreshRecords();
}

$("file").addEventListener("change", (e) => {
  const f = e.target.files[0];
  if (f) classifyBlob(f, f.name, "upload");
  e.target.value = "";
});

document.querySelectorAll(".sample-grid img").forEach((img) =>
  img.addEventListener("click", async () => {
    const blob = await (await fetch(img.src)).blob();
    classifyBlob(blob, img.dataset.name, "sample");
  })
);

// camera capture (works on localhost or https)
let stream = null;
$("camBtn").addEventListener("click", async () => {
  if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; $("video").hidden = true; $("snapBtn").hidden = true; $("camBtn").textContent = "Use camera"; return; }
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
    $("video").srcObject = stream; $("video").hidden = false; $("snapBtn").hidden = false; $("camBtn").textContent = "Stop camera";
  } catch (err) { alert("Camera not available: " + err.message); }
});
$("snapBtn").addEventListener("click", () => {
  const v = $("video"), c = $("canvas");
  c.width = v.videoWidth; c.height = v.videoHeight;
  c.getContext("2d").drawImage(v, 0, 0);
  c.toBlob((b) => classifyBlob(b, "camera.jpg", "camera"), "image/jpeg", 0.9);
});

async function refreshBins() {
  const bins = await (await fetch("/api/bins")).json();
  $("binGrid").innerHTML = bins.map((b) => `
    <div class="bin ${b.state}">
      <div class="can">
        <div class="fill" style="height:${b.fill_percent}%;background:${colourVar(b.colour)}"></div>
        <div class="pct"><span>${Math.round(b.fill_percent)}%</span></div>
      </div>
      <div class="id">${esc(b.bin_id)}</div>
      <div class="loc">${esc(b.colour)} · ${esc(b.location.replace("Ward 3 - ", ""))}</div>
      <button class="btn small" data-collect="${esc(b.bin_id)}">Mark collected</button>
    </div>`).join("");
  document.querySelectorAll("[data-collect]").forEach((btn) =>
    btn.addEventListener("click", async () => { await fetch(`/api/bins/${btn.dataset.collect}/collect`, { method: "POST" }); refreshAll(); })
  );
}

async function refreshAlerts() {
  const alerts = await (await fetch("/api/alerts")).json();
  $("alertList").innerHTML = alerts.length
    ? alerts.map((a) => `<li class="${a.level}"><span><b>${a.level.toUpperCase()}</b> · ${esc(a.message)}<br><small>${esc(a.ts.replace("T", " "))}</small></span></li>`).join("")
    : `<li class="muted">No open alerts.</li>`;
}

async function refreshRecords() {
  const { records, counts } = await (await fetch("/api/records")).json();
  $("counts").innerHTML = Object.entries(counts).map(([k, n]) => `<span>${esc(window.CATEGORIES[k][0])}: ${n}</span>`).join("");
  $("recordBody").innerHTML = records.length
    ? records.map((r) => `<tr><td>${esc(r.ts.replace("T", " "))}</td><td>${esc(r.label)}${r.needs_manual_check ? '<span class="flag">check</span>' : ""}</td>
        <td>${(r.confidence * 100).toFixed(1)}%</td><td>${esc(r.bin_id)}</td><td>${esc(r.source)}</td></tr>`).join("")
    : `<tr><td colspan="5" class="muted">Nothing classified yet.</td></tr>`;
}

function refreshAll() { refreshBins(); refreshAlerts(); refreshRecords(); }
refreshAll();
setInterval(() => { refreshBins(); refreshAlerts(); }, 3000);
