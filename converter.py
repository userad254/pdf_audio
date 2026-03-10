import os
import re
import uuid
import asyncio
import pymupdf
import edge_tts
import ffmpeg
import requests
import tempfile
from pathlib import Path

# ── Voix disponibles ──────────────────────────────────────────────────────────
VOICES = {
    "fr": [
        {"id": "fr-FR-HenriNeural",    "label": "Henri (FR) — Homme",  "lang": "fr"},
        {"id": "fr-FR-DeniseNeural",   "label": "Denise (FR) — Femme", "lang": "fr"},
        {"id": "fr-BE-GerardNeural",   "label": "Gérard (BE) — Homme", "lang": "fr"},
        {"id": "fr-CA-SylvieNeural",   "label": "Sylvie (CA) — Femme", "lang": "fr"},
    ],
    "en": [
        {"id": "en-US-GuyNeural",      "label": "Guy (US) — Male",     "lang": "en"},
        {"id": "en-US-JennyNeural",    "label": "Jenny (US) — Female", "lang": "en"},
        {"id": "en-GB-RyanNeural",     "label": "Ryan (GB) — Male",    "lang": "en"},
        {"id": "en-GB-SoniaNeural",    "label": "Sonia (GB) — Female", "lang": "en"},
    ],
}

ALL_VOICES = VOICES["fr"] + VOICES["en"]


# ── Extraction du texte ───────────────────────────────────────────────────────
def extraire_texte_pdf(chemin_pdf: str) -> str:
    """Extrait et nettoie le texte d'un fichier PDF."""
    with pymupdf.open(chemin_pdf) as doc:
        pages_texte = [page.get_text() for page in doc]
    texte_brut = "".join(pages_texte)
    if not texte_brut.strip():
        raise ValueError("Aucun texte extractible dans ce PDF.")
    texte_propre = re.sub(r'\s+', ' ', texte_brut).strip()
    return texte_propre


# ── Téléchargement depuis URL ─────────────────────────────────────────────────
def telecharger_pdf(url: str, dossier_tmp: str) -> str:
    """Télécharge un PDF depuis une URL et retourne le chemin local."""
    resp = requests.get(url, timeout=30, stream=True)
    resp.raise_for_status()
    content_type = resp.headers.get("Content-Type", "")
    if "pdf" not in content_type and not url.lower().endswith(".pdf"):
        raise ValueError("L'URL ne pointe pas vers un fichier PDF valide.")
    dest = os.path.join(dossier_tmp, f"downloaded_{uuid.uuid4().hex}.pdf")
    with open(dest, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)
    return dest


# ── Découpage du texte ────────────────────────────────────────────────────────
def decouper_texte(texte: str, max_caracteres: int = 3000) -> list[str]:
    """Découpe le texte en morceaux respectant les fins de mots."""
    morceaux = []
    debut = 0
    while debut < len(texte):
        fin = debut + max_caracteres
        if fin >= len(texte):
            morceaux.append(texte[debut:])
            break
        espace = texte.rfind(' ', debut, fin + 1)
        if espace == -1:
            espace = fin
        morceaux.append(texte[debut:espace])
        debut = espace + 1
    return morceaux


# ── Conversion TTS + concaténation ───────────────────────────────────────────
async def convertir_morceaux(
    morceaux: list[str],
    fichier_sortie: str,
    voice_id: str = "fr-FR-HenriNeural",
    progress_callback=None,
):
    """
    Génère l'audio morceau par morceau puis concatène avec ffmpeg.
    progress_callback(current, total) est appelé après chaque morceau.
    """
    dossier_tmp = tempfile.mkdtemp()
    audios = []
    total = len(morceaux)

    try:
        for i, morceau in enumerate(morceaux):
            chemin_tmp = os.path.join(dossier_tmp, f"morceau_{i}.mp3")
            communicate = edge_tts.Communicate(morceau, voice_id)
            await communicate.save(chemin_tmp)
            audios.append(chemin_tmp)
            if progress_callback:
                progress_callback(i + 1, total)

        # Concaténation ffmpeg
        concat_str = "concat:" + "|".join(audios)
        (
            ffmpeg
            .input(concat_str)
            .output(fichier_sortie, c='copy')
            .overwrite_output()
            .run(quiet=True)
        )
    finally:
        for f in audios:
            if os.path.exists(f):
                os.remove(f)
        try:
            os.rmdir(dossier_tmp)
        except OSError:
            pass


# ── Point d'entrée principal ──────────────────────────────────────────────────
def lancer_conversion(
    source: str,
    fichier_sortie: str,
    voice_id: str = "fr-FR-HenriNeural",
    est_url: bool = False,
    progress_callback=None,
):
    """
    Orchestre toute la conversion :
      1. Téléchargement si URL
      2. Extraction du texte
      3. Découpage
      4. TTS + concaténation
    Retourne le nombre de morceaux traités.
    """
    chemin_pdf = source
    pdf_temporaire = None

    try:
        if est_url:
            dossier_tmp = tempfile.mkdtemp()
            chemin_pdf = telecharger_pdf(source, dossier_tmp)
            pdf_temporaire = chemin_pdf

        texte = extraire_texte_pdf(chemin_pdf)
        morceaux = decouper_texte(texte)

        asyncio.run(
            convertir_morceaux(morceaux, fichier_sortie, voice_id, progress_callback)
        )
        return len(morceaux)

    finally:
        if pdf_temporaire and os.path.exists(pdf_temporaire):
            os.remove(pdf_temporaire)