# 🎧 PDF to Audiobook

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.x-green.svg)](https://flask.palletsprojects.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Convertisseur web de PDF en livre audio** — propulsé par **edge-tts**, **PyMuPDF** et **Flask**.
👤 **Créé par [Adamou Soumana](https://github.com/AdamouSoumana)**
---

## ✨ Fonctionnalités

- 📤 **Upload de fichier** PDF local (drag & drop ou sélecteur)
- 🔗 **Conversion depuis une URL** pointant vers un PDF public
- 🎙️ **8 voix neuronales** — Français (FR, BE, CA) et Anglais (US, GB)
- 📊 **Barre de progression en temps réel** via Server-Sent Events (SSE)
- 🎵 **Lecteur audio intégré** avec contrôle de vitesse (0.75× → 2×)
- ⬇️ **Export MP3** téléchargeable
- 🌙 Design dark editorial responsive (Bootstrap 5 + CSS custom)
- 🧹 **Nettoyage automatique** des fichiers temporaires

---

## 🛠️ Stack technique

| Couche       | Technologie                        |
|--------------|------------------------------------|
| Backend      | Flask 3, Python 3.10+              |
| TTS          | edge-tts (Microsoft Neural Voices) |
| Extraction   | PyMuPDF (fitz)                     |
| Audio merge  | ffmpeg-python                      |
| Streaming    | Server-Sent Events (SSE)           |
| Frontend     | Bootstrap 5.3, Vanilla JS          |

---

## 🚀 Installation

### Prérequis

- Python 3.10 ou supérieur
- ffmpeg installé sur votre système

### Étapes

```bash
# 1. Cloner le projet
git clone https://github.com/[VotreNom]/pdf-to-audiobook.git
cd pdf-to-audiobook

# 2. Créer un environnement virtuel
python -m venv venv

# Windows :
venv\Scripts\activate
# macOS/Linux :
source venv/bin/activate

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Installer ffmpeg
# Ubuntu/Debian :
sudo apt install ffmpeg

# macOS :
brew install ffmpeg

# Windows : 
# Télécharger depuis https://ffmpeg.org/download.html
# Ajouter au PATH système

# 5. Lancer l'application
python app.py
