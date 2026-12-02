# PV Diplômes — annulation & réimpression

Application **React (Vite) + Flask** : on charge le fichier Excel des diplômes annulés, on coche les lignes,
et l'application génère les **PV Word (.docx)** d'annulation et de réimpression (zip), un PV par
groupe *filière + année + motif* (option : + date d'édition).

## Lancer en local
```bash
# Terminal 1 – API
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py                      # http://localhost:5000

# Terminal 2 – Interface
cd frontend && npm install && npm run dev    # http://localhost:5173 (proxy /api -> :5000)
```
Tests : `cd backend && python -m pytest -q`

## Ce que l'application détecte dans l'Excel
- Colonnes lues par leur titre (ordre libre) : *Ancien/Nouveau N° de série, Ancien/Nouveau N° diplôme, Prénom,
  Filière, Filière Agresso, Année de diplomation, Motif, Date d'édition…* Une colonne **Sexe/Genre** (F/M) est utilisée si elle existe.
- **Genre** (lauréat / lauréate) : sinon deviné d'après le prénom ; modifiable ligne par ligne dans le tableau.
- **Motifs** reconnus automatiquement (bourrage, endommagé, paramétrage imprimante, double impression, impression inversée,
  décrets, logo ABET, intitulé de filière, date du jury, option, état civil, duplicata…). Les textes sont dans `backend/pv/motifs.py`.
- Suites de numéros écrites « de X à Y », singulier/pluriel gérés, numéros de diplôme « inchangés » ou « nouveaux ».
- Signataires et lieu : `backend/config.py` (ou variables `PV_RESP_NOM`, `PV_DIR_NOM`, `PV_LIEU`).
- Modèle Word (logo) : `backend/assets/base.docx`.

## Déploiement sur Render
1. Poussez le dépôt sur GitHub.
2. Dans Render, ouvrez le Blueprint lié au dépôt puis choisissez **Sync / Apply** pour appliquer les changements de `render.yaml`. Le Blueprint crée le backend `pv-diplomes-api` et le site statique `pv-diplomes-web`.
3. Le frontend appelle `https://pv-diplomes-api.onrender.com`; l'API autorise l'origine du site `https://pv-diplomes-web.onrender.com`.
4. Les deux services redéploient automatiquement les prochains commits.

## CI/CD GitHub Actions (`.github/workflows/ci.yml`)
- Sur chaque push/PR : tests backend + build frontend.
- Sur `main` (si tout est vert et le déploiement activé) : appel des **Deploy Hooks** Render pour l'API et le site.
- Dans GitHub (*Settings → Secrets and variables → Actions*), ajoutez les secrets `RENDER_API_DEPLOY_HOOK` et `RENDER_WEB_DEPLOY_HOOK` (Render → service → *Settings → Deploy Hook*), puis la variable `RENDER_DEPLOY_ENABLED` avec la valeur `true`.
- Plan gratuit Render : l'API s'endort après 15 min ; la première requête prend ~30 s.
