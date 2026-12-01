import { useState } from "react";
import { generatePV, parseExcel, previewPV } from "./api.js";

const today = () => new Date().toISOString().slice(0, 10);

export default function App() {
  const [rows, setRows] = useState([]);
  const [selected, setSelected] = useState(new Set());
  const [filters, setFilters] = useState({ code: "", annee: "", categorie: "", sansPV: true, q: "" });
  const [opts, setOpts] = useState({
    date_mode: "manual",
    date: today(),
    by_edition_date: false,
    types: ["annulation", "reimpression"],
  });
  const [groups, setGroups] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const uniq = (k) => [...new Set(rows.map((r) => r[k]).filter(Boolean))].sort();

  const visible = rows.filter(
    (r) =>
      (!filters.code || r.code === filters.code) &&
      (!filters.annee || r.annee === filters.annee) &&
      (!filters.categorie || r.categorie === filters.categorie) &&
      (!filters.sansPV || r.observations.toLowerCase().startsWith("sans pv")) &&
      (!filters.q ||
        `${r.nom} ${r.prenom} ${r.ancien_serie} ${r.motif}`.toLowerCase().includes(filters.q.toLowerCase()))
  );
  const chosen = rows.filter((r) => selected.has(r.id));

  async function onFile(e) {
    const f = e.target.files[0];
    if (!f) return;
    setError("");
    setGroups(null);
    setBusy("Lecture du fichier…");
    try {
      const data = await parseExcel(f);
      setRows(data.rows);
      setSelected(new Set(data.rows.filter((r) => r.observations.toLowerCase().startsWith("sans pv")).map((r) => r.id)));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  const toggle = (id) =>
    setSelected((s) => {
      const n = new Set(s);
      n.has(id) ? n.delete(id) : n.add(id);
      return n;
    });

  const selectVisible = (on) =>
    setSelected((s) => {
      const n = new Set(s);
      visible.forEach((r) => (on ? n.add(r.id) : n.delete(r.id)));
      return n;
    });

  const setGenre = (id, genre) =>
    setRows((rs) => rs.map((r) => (r.id === id ? { ...r, genre, genre_source: "manuel" } : r)));

  const toggleType = (t) =>
    setOpts((o) => ({ ...o, types: o.types.includes(t) ? o.types.filter((x) => x !== t) : [...o.types, t] }));

  async function run(kind) {
    setError("");
    setBusy(kind === "preview" ? "Calcul de l’aperçu…" : "Génération des PV…");
    try {
      if (kind === "preview") setGroups((await previewPV(chosen, opts)).groups);
      else await generatePV(chosen, opts);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  const unknownGender = chosen.filter((r) => !r.genre).length;

  return (
    <div className="page">
      <h1>Générateur de PV — annulation &amp; réimpression de diplômes</h1>

      <section className="card">
        <h2>1. Fichier Excel</h2>
        <input type="file" accept=".xlsx,.xlsm" onChange={onFile} />
        {rows.length > 0 && <p>{rows.length} lignes lues — {selected.size} sélectionnées.</p>}
      </section>

      {rows.length > 0 && (
        <>
          <section className="card">
            <h2>2. Lignes concernées</h2>
            <div className="filters">
              <select value={filters.code} onChange={(e) => setFilters({ ...filters, code: e.target.value })}>
                <option value="">Toutes filières</option>
                {uniq("code").map((c) => <option key={c}>{c}</option>)}
              </select>
              <select value={filters.annee} onChange={(e) => setFilters({ ...filters, annee: e.target.value })}>
                <option value="">Toutes années</option>
                {uniq("annee").map((c) => <option key={c}>{c}</option>)}
              </select>
              <select value={filters.categorie} onChange={(e) => setFilters({ ...filters, categorie: e.target.value })}>
                <option value="">Tous motifs</option>
                {uniq("categorie").map((c) => <option key={c}>{c}</option>)}
              </select>
              <input placeholder="Recherche (nom, série, motif)" value={filters.q}
                onChange={(e) => setFilters({ ...filters, q: e.target.value })} />
              <label><input type="checkbox" checked={filters.sansPV}
                onChange={(e) => setFilters({ ...filters, sansPV: e.target.checked })} /> « Sans PV » seulement</label>
              <button onClick={() => selectVisible(true)}>Tout cocher (filtre)</button>
              <button onClick={() => selectVisible(false)}>Tout décocher</button>
            </div>
            <div className="tablewrap">
              <table>
                <thead>
                  <tr><th></th><th>Ancien série</th><th>Nouveau série</th><th>N° diplôme</th><th>Nom</th><th>Prénom</th>
                    <th>Genre</th><th>Filière</th><th>Année</th><th>Motif</th><th>Édition</th></tr>
                </thead>
                <tbody>
                  {visible.map((r) => (
                    <tr key={r.id} className={selected.has(r.id) ? "on" : ""}>
                      <td><input type="checkbox" checked={selected.has(r.id)} onChange={() => toggle(r.id)} /></td>
                      <td>{r.ancien_serie}</td><td>{r.nouveau_serie}</td><td>{r.ancien_diplome}</td>
                      <td>{r.nom}</td><td>{r.prenom}</td>
                      <td>
                        <select value={r.genre} className={r.genre ? "" : "warn"}
                          onChange={(e) => setGenre(r.id, e.target.value)}>
                          <option value="">?</option><option value="F">Fille</option><option value="M">Garçon</option>
                        </select>
                      </td>
                      <td>{r.code}</td><td>{r.annee}</td><td title={r.motif}>{r.motif}</td><td>{r.date_edition}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {unknownGender > 0 && (
              <p className="warntext">{unknownGender} ligne(s) sans genre : le PV dira « lauréat(e) ». Choisissez Fille/Garçon.</p>
            )}
          </section>

          <section className="card">
            <h2>3. Options</h2>
            <div className="filters">
              <label><input type="checkbox" checked={opts.types.includes("annulation")} onChange={() => toggleType("annulation")} /> PV d’annulation</label>
              <label><input type="checkbox" checked={opts.types.includes("reimpression")} onChange={() => toggleType("reimpression")} /> PV de réimpression</label>
              <label>Date du PV :
                <select value={opts.date_mode} onChange={(e) => setOpts({ ...opts, date_mode: e.target.value })}>
                  <option value="manual">Date choisie</option>
                  <option value="edition">Date d’édition (Excel)</option>
                </select>
              </label>
              {opts.date_mode === "manual" && (
                <input type="date" value={opts.date} onChange={(e) => setOpts({ ...opts, date: e.target.value })} />
              )}
              <label><input type="checkbox" checked={opts.by_edition_date}
                onChange={(e) => setOpts({ ...opts, by_edition_date: e.target.checked })} /> Un PV par date d’édition</label>
            </div>
            <div className="actions">
              <button disabled={!chosen.length || !!busy} onClick={() => run("preview")}>Aperçu</button>
              <button className="primary" disabled={!chosen.length || !opts.types.length || !!busy} onClick={() => run("generate")}>
                Télécharger les PV (.zip)
              </button>
              {busy && <span>{busy}</span>}
            </div>
          </section>
        </>
      )}

      {error && <div className="error">{error}</div>}

      {groups && (
        <section className="card">
          <h2>Aperçu — {groups.length} groupe(s) → {groups.length * opts.types.length} PV</h2>
          {groups.map((g) => (
            <details key={g.key}>
              <summary>
                <b>{g.code || g.filiere || "Sans filière"}</b> · {g.annee || "—"} · {g.categorie} · {g.count} diplôme(s)
                {[...g.annulation.warnings, ...g.reimpression.warnings].length > 0 && <span className="warntext"> ⚠</span>}
              </summary>
              {opts.types.map((t) => (
                <div key={t} className="pvbox">
                  <h4>{g[t].title}</h4>
                  {g[t].heading.map((h, i) => <p key={i}><b>{h}</b></p>)}
                  {g[t].body.map((b, i) => <p key={i}>{b}</p>)}
                  <p className="right">{g[t].date}</p>
                  {g[t].warnings.map((w, i) => <p key={i} className="warntext">⚠ {w}</p>)}
                </div>
              ))}
            </details>
          ))}
        </section>
      )}
    </div>
  );
}
