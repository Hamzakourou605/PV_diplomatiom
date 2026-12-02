import os
from pathlib import Path

from flask import Flask, jsonify, request, send_file, send_from_directory

from pv import excel, generator

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024
ORIGIN = os.getenv("FRONTEND_ORIGIN", "*")
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


@app.after_request
def cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = ORIGIN
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    resp.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    resp.headers["Access-Control-Expose-Headers"] = "Content-Disposition"
    return resp


@app.route("/api/<path:_>", methods=["OPTIONS"])
def options(_):
    return "", 204


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/parse")
def parse():
    f = request.files.get("file")
    if not f:
        return jsonify(error="Aucun fichier reçu."), 400
    try:
        return jsonify(excel.parse_workbook(f.read()))
    except ValueError as e:
        return jsonify(error=str(e)), 422
    except Exception:
        return jsonify(error="Fichier Excel illisible (.xlsx attendu)."), 422


def _payload():
    d = request.get_json(silent=True) or {}
    rows, opts = d.get("rows") or [], d.get("options") or {}
    if not rows:
        return None, None, (jsonify(error="Aucune ligne sélectionnée."), 400)
    return rows, opts, None


@app.post("/api/preview")
def preview():
    rows, opts, err = _payload()
    return err or jsonify(groups=generator.preview(rows, opts))


@app.post("/api/generate")
def generate():
    rows, opts, err = _payload()
    if err:
        return err
    return send_file(generator.generate_zip(rows, opts), mimetype="application/zip",
                     as_attachment=True, download_name="PV_diplomes.zip")


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def frontend(path):
    if path.startswith("api/"):
        return jsonify(error="Route API introuvable."), 404
    if not FRONTEND_DIST.is_dir():
        return "Frontend non construit.", 503
    file_path = FRONTEND_DIST / path
    if path and file_path.is_file():
        return send_from_directory(FRONTEND_DIST, path)
    return send_from_directory(FRONTEND_DIST, "index.html")


if __name__ == "__main__":
    app.run(debug=True, port=int(os.getenv("PORT", 5000)))
