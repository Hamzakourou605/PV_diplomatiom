// En dev : proxy Vite -> Flask.
// En prod : utiliser la variable Render si elle existe, sinon l'API nommee dans render.yaml.
const configuredBase = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const productionBase =
  typeof window !== "undefined" && window.location.hostname === "pv-diplomes-web.onrender.com"
    ? "https://pv-diplomes-api.onrender.com"
    : "";
const BASE = configuredBase || productionBase;

async function check(res) {
  if (res.ok) return res;
  let msg = `Erreur ${res.status}`;
  try {
    msg = (await res.json()).error || msg;
  } catch {}
  throw new Error(msg);
}

export async function parseExcel(file) {
  const fd = new FormData();
  fd.append("file", file);
  const res = await check(await fetch(`${BASE}/api/parse`, { method: "POST", body: fd }));
  return res.json();
}

const post = (path, body) =>
  fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).then(check);

export async function previewPV(rows, options) {
  return (await post("/api/preview", { rows, options })).json();
}

export async function generatePV(rows, options) {
  const blob = await (await post("/api/generate", { rows, options })).blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "PV_diplomes.zip";
  a.click();
  URL.revokeObjectURL(a.href);
}
