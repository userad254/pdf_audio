import os
import uuid
import json
import threading
from pathlib import Path
from flask import (
    Flask, render_template, request, redirect,
    url_for, send_from_directory, Response, jsonify, session
)
from werkzeug.utils import secure_filename
from converter import lancer_conversion, ALL_VOICES

# ── Configuration ─────────────────────────────────────────────────────────────
BASE_DIR      = Path(__file__).parent
UPLOAD_FOLDER = BASE_DIR / "uploads"
OUTPUT_FOLDER = BASE_DIR / "outputs"
ALLOWED_EXT   = {"pdf"}
MAX_FILE_MB   = 50  # taille max upload en Mo

UPLOAD_FOLDER.mkdir(exist_ok=True)
OUTPUT_FOLDER.mkdir(exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")
app.config["UPLOAD_FOLDER"]    = str(UPLOAD_FOLDER)
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_MB * 1024 * 1024

# ── Stockage en mémoire des jobs ──────────────────────────────────────────────
# Structure : { job_id: { "status": "pending|running|done|error",
#                         "progress": 0-100,
#                         "current": int, "total": int,
#                         "output_file": str|None,
#                         "error": str|None } }
jobs: dict[str, dict] = {}
jobs_lock = threading.Lock()


# ── Helpers ───────────────────────────────────────────────────────────────────
def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT


def get_job(job_id: str) -> dict | None:
    with jobs_lock:
        return jobs.get(job_id)


def update_job(job_id: str, **kwargs):
    with jobs_lock:
        if job_id in jobs:
            jobs[job_id].update(kwargs)


# ── Routes principales ────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html", voices=ALL_VOICES)


@app.route("/convert", methods=["POST"])
def convert():
    """Lance la conversion dans un thread et retourne le job_id."""
    voice_id  = request.form.get("voice", "fr-FR-HenriNeural")
    source_type = request.form.get("source_type", "file")  # "file" ou "url"

    # Validation de la voix
    valid_ids = [v["id"] for v in ALL_VOICES]
    if voice_id not in valid_ids:
        return jsonify({"error": "Voix invalide."}), 400

    job_id = uuid.uuid4().hex
    output_filename = f"audiobook_{job_id}.mp3"
    output_path = str(OUTPUT_FOLDER / output_filename)

    # ── Source : fichier uploadé ──
    if source_type == "file":
        if "pdf_file" not in request.files:
            return jsonify({"error": "Aucun fichier fourni."}), 400
        f = request.files["pdf_file"]
        if f.filename == "":
            return jsonify({"error": "Nom de fichier vide."}), 400
        if not allowed_file(f.filename):
            return jsonify({"error": "Seuls les fichiers PDF sont acceptés."}), 400
        safe_name = secure_filename(f.filename)
        upload_path = str(UPLOAD_FOLDER / f"{job_id}_{safe_name}")
        f.save(upload_path)
        source  = upload_path
        est_url = False

    # ── Source : URL ──
    elif source_type == "url":
        url = request.form.get("pdf_url", "").strip()
        if not url:
            return jsonify({"error": "URL vide."}), 400
        if not url.startswith(("http://", "https://")):
            return jsonify({"error": "URL invalide (doit commencer par http/https)."}), 400
        source  = url
        est_url = True
        upload_path = None

    else:
        return jsonify({"error": "Type de source inconnu."}), 400

    # Initialise le job
    with jobs_lock:
        jobs[job_id] = {
            "status":      "pending",
            "progress":    0,
            "current":     0,
            "total":       0,
            "output_file": output_filename,
            "error":       None,
            "upload_path": upload_path if source_type == "file" else None,
        }

    # Lance la conversion dans un thread daemon
    thread = threading.Thread(
        target=_run_conversion,
        args=(job_id, source, output_path, voice_id, est_url),
        daemon=True,
    )
    thread.start()

    return jsonify({"job_id": job_id})


def _run_conversion(job_id, source, output_path, voice_id, est_url):
    """Exécuté dans un thread séparé."""
    update_job(job_id, status="running")

    def on_progress(current, total):
        pct = int((current / total) * 100) if total else 0
        update_job(job_id, current=current, total=total, progress=pct)

    try:
        lancer_conversion(
            source=source,
            fichier_sortie=output_path,
            voice_id=voice_id,
            est_url=est_url,
            progress_callback=on_progress,
        )
        update_job(job_id, status="done", progress=100)
    except Exception as e:
        update_job(job_id, status="error", error=str(e))
    finally:
        # Nettoyage du PDF uploadé
        with jobs_lock:
            up = jobs[job_id].get("upload_path")
        if up and os.path.exists(up):
            os.remove(up)


# ── SSE : flux de progression ─────────────────────────────────────────────────
@app.route("/progress/<job_id>")
def progress(job_id: str):
    """Endpoint SSE — envoie la progression jusqu'à done/error."""
    def event_stream():
        import time
        while True:
            job = get_job(job_id)
            if job is None:
                data = json.dumps({"status": "error", "error": "Job introuvable."})
                yield f"data: {data}\n\n"
                break

            payload = {
                "status":   job["status"],
                "progress": job["progress"],
                "current":  job["current"],
                "total":    job["total"],
            }
            if job["status"] == "error":
                payload["error"] = job["error"]
            if job["status"] == "done":
                payload["redirect"] = f"/result/{job_id}"

            yield f"data: {json.dumps(payload)}\n\n"

            if job["status"] in ("done", "error"):
                break
            time.sleep(0.8)

    return Response(
        event_stream(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",   # important pour Nginx
        },
    )


# ── Page résultat ─────────────────────────────────────────────────────────────
@app.route("/result/<job_id>")
def result(job_id: str):
    job = get_job(job_id)
    if not job or job["status"] != "done":
        return redirect(url_for("index"))
    return render_template("result.html", job_id=job_id, filename=job["output_file"])


# ── Téléchargement ────────────────────────────────────────────────────────────
@app.route("/download/<job_id>")
def download(job_id: str):
    job = get_job(job_id)
    if not job or job["status"] != "done":
        return jsonify({"error": "Fichier non disponible."}), 404
    return send_from_directory(
        str(OUTPUT_FOLDER),
        job["output_file"],
        as_attachment=True,
        download_name="audiobook.mp3",
    )


# ── Nettoyage à la demande ────────────────────────────────────────────────────
@app.route("/cleanup/<job_id>", methods=["POST"])
def cleanup(job_id: str):
    """Supprime le fichier audio généré et le job du dictionnaire."""
    job = get_job(job_id)
    if job:
        out = OUTPUT_FOLDER / job["output_file"]
        if out.exists():
            out.unlink()
        with jobs_lock:
            jobs.pop(job_id, None)
    return jsonify({"ok": True})


# ── Gestion des erreurs HTTP ──────────────────────────────────────────────────
@app.errorhandler(413)
def too_large(e):
    return jsonify({"error": f"Fichier trop volumineux (max {MAX_FILE_MB} Mo)."}), 413

@app.errorhandler(404)
def not_found(e):
    return render_template("index.html", voices=ALL_VOICES), 404


# ── Entrée ────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app.run(debug=True, threaded=True)