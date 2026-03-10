/* ═══════════════════════════════════════════════════════════════════════════
   PDF to Audiobook — main.js
   ═══════════════════════════════════════════════════════════════════════════ */

document.addEventListener('DOMContentLoaded', () => {

  // ── Références DOM ────────────────────────────────────────────────────────
  const form          = document.getElementById('convertForm');
  const btnConvert    = document.getElementById('btnConvert');

  // Tabs
  const sourceTabs    = document.querySelectorAll('.source-tab');
  const panelFile     = document.getElementById('panel-file');
  const panelUrl      = document.getElementById('panel-url');

  // Fichier
  const dropZone      = document.getElementById('dropZone');
  const fileInput     = document.getElementById('pdf_file');
  const fileInfo      = document.getElementById('fileInfo');
  const fileName      = document.getElementById('fileName');
  const dropZoneInner = dropZone?.querySelector('.drop-zone-inner');
  const removeFileBtn = document.getElementById('removeFile');

  // URL
  const urlInput      = document.getElementById('pdf_url');

  // Voix
  const voiceCards    = document.querySelectorAll('.voice-card');
  const langBtns      = document.querySelectorAll('.lang-btn');

  // Progression
  const progressPanel = document.getElementById('progressPanel');
  const progressFill  = document.getElementById('progressFill');
  const progressPct   = document.getElementById('progressPct');
  const progressChunks= document.getElementById('progressChunks');
  const progressDetail= document.getElementById('progressDetail');
  const errorBox      = document.getElementById('errorBox');
  const errorMsg      = document.getElementById('errorMsg');

  // État courant
  let currentSource = 'file';
  let currentFile   = null;
  let activeSSE     = null;


  // ════════════════════════════════════════════════════════════════════════
  // 1. TABS — bascule Fichier / URL
  // ════════════════════════════════════════════════════════════════════════
  sourceTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      const src = tab.dataset.source;
      if (src === currentSource) return;
      currentSource = src;

      sourceTabs.forEach(t => t.classList.remove('active'));
      tab.classList.add('active');

      if (src === 'file') {
        panelFile.classList.add('active');
        panelUrl.classList.remove('active');
      } else {
        panelUrl.classList.add('active');
        panelFile.classList.remove('active');
      }
    });
  });


  // ════════════════════════════════════════════════════════════════════════
  // 2. DROP ZONE — clic + drag & drop
  // ════════════════════════════════════════════════════════════════════════
  if (dropZone) {
    // Clic sur la zone → ouvre le sélecteur de fichier
    dropZone.addEventListener('click', (e) => {
      if (e.target === removeFileBtn || removeFileBtn?.contains(e.target)) return;
      fileInput.click();
    });

    // Drag events
    ['dragenter', 'dragover'].forEach(evt => {
      dropZone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropZone.classList.add('drag-over');
      });
    });

    ['dragleave', 'dragend', 'drop'].forEach(evt => {
      dropZone.addEventListener(evt, () => {
        dropZone.classList.remove('drag-over');
      });
    });

    dropZone.addEventListener('drop', (e) => {
      e.preventDefault();
      const files = e.dataTransfer?.files;
      if (files && files.length > 0) {
        handleFile(files[0]);
      }
    });

    // Sélection via input
    fileInput.addEventListener('change', () => {
      if (fileInput.files.length > 0) {
        handleFile(fileInput.files[0]);
      }
    });

    // Bouton supprimer le fichier
    removeFileBtn?.addEventListener('click', (e) => {
      e.stopPropagation();
      clearFile();
    });
  }

  function handleFile(file) {
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      showInlineError('Seuls les fichiers PDF sont acceptés.');
      return;
    }
    const maxBytes = 50 * 1024 * 1024;
    if (file.size > maxBytes) {
      showInlineError('Fichier trop volumineux (max 50 Mo).');
      return;
    }
    currentFile = file;
    fileName.textContent = file.name;
    dropZoneInner?.classList.add('d-none');
    fileInfo.classList.remove('d-none');
  }

  function clearFile() {
    currentFile = null;
    fileInput.value = '';
    fileInfo.classList.add('d-none');
    dropZoneInner?.classList.remove('d-none');
  }


  // ════════════════════════════════════════════════════════════════════════
  // 3. SÉLECTION DE VOIX
  // ════════════════════════════════════════════════════════════════════════
  voiceCards.forEach(card => {
    card.addEventListener('click', () => {
      voiceCards.forEach(c => c.classList.remove('selected'));
      card.classList.add('selected');
      const radio = card.querySelector('input[type="radio"]');
      if (radio) radio.checked = true;
    });
  });

  // Filtre par langue
  langBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const lang = btn.dataset.lang;
      langBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');

      voiceCards.forEach(card => {
        const cardLang = card.dataset.lang;
        if (lang === 'all' || cardLang === lang) {
          card.classList.remove('hidden');
        } else {
          card.classList.add('hidden');
        }
      });

      // Si la voix sélectionnée est masquée → sélectionner la première visible
      const selected = document.querySelector('.voice-card.selected');
      if (selected && selected.classList.contains('hidden')) {
        const firstVisible = document.querySelector('.voice-card:not(.hidden)');
        if (firstVisible) firstVisible.click();
      }
    });
  });


  // ════════════════════════════════════════════════════════════════════════
  // 4. SOUMISSION DU FORMULAIRE
  // ════════════════════════════════════════════════════════════════════════
  form?.addEventListener('submit', async (e) => {
    e.preventDefault();

    // Validation
    if (currentSource === 'file' && !currentFile) {
      showInlineError('Veuillez sélectionner un fichier PDF.');
      return;
    }
    if (currentSource === 'url') {
      const url = urlInput?.value.trim();
      if (!url) {
        showInlineError('Veuillez entrer une URL.');
        return;
      }
      if (!url.startsWith('http://') && !url.startsWith('https://')) {
        showInlineError('URL invalide (doit commencer par http:// ou https://).');
        return;
      }
    }

    // Construire le FormData
    const formData = new FormData();
    formData.append('source_type', currentSource);

    const selectedVoice = document.querySelector('input[name="voice"]:checked');
    formData.append('voice', selectedVoice ? selectedVoice.value : 'fr-FR-HenriNeural');

    if (currentSource === 'file') {
      formData.append('pdf_file', currentFile);
    } else {
      formData.append('pdf_url', urlInput.value.trim());
    }

    // Lancer
    setUILoading(true);
    showProgressPanel();
    resetProgress();

    try {
      const resp = await fetch('/convert', { method: 'POST', body: formData });
      const data = await resp.json();

      if (!resp.ok || data.error) {
        throw new Error(data.error || 'Erreur serveur.');
      }

      startSSE(data.job_id);

    } catch (err) {
      showError(err.message || 'Une erreur inattendue s\'est produite.');
      setUILoading(false);
    }
  });


  // ════════════════════════════════════════════════════════════════════════
  // 5. SSE — progression en temps réel
  // ════════════════════════════════════════════════════════════════════════
  function startSSE(jobId) {
    if (activeSSE) activeSSE.close();

    const es = new EventSource(`/progress/${jobId}`);
    activeSSE = es;

    es.onmessage = (event) => {
      let payload;
      try { payload = JSON.parse(event.data); }
      catch { return; }

      const { status, progress, current, total, error, redirect } = payload;

      // Mise à jour de la barre
      updateProgress(progress, current, total, status);

      if (status === 'done' && redirect) {
        es.close();
        activeSSE = null;
        // Courte pause pour que l'utilisateur voie 100%
        setTimeout(() => { window.location.href = redirect; }, 700);
      }

      if (status === 'error') {
        es.close();
        activeSSE = null;
        showError(error || 'Une erreur est survenue pendant la conversion.');
        setUILoading(false);
      }
    };

    es.onerror = () => {
      es.close();
      activeSSE = null;
      showError('Connexion perdue. Veuillez réessayer.');
      setUILoading(false);
    };
  }


  // ════════════════════════════════════════════════════════════════════════
  // 6. HELPERS UI
  // ════════════════════════════════════════════════════════════════════════
  function setUILoading(loading) {
    if (!btnConvert) return;
    btnConvert.disabled = loading;
    const icon = btnConvert.querySelector('i');
    const label = btnConvert.querySelector('span:last-child');
    if (loading) {
      icon?.classList.replace('bi-play-circle-fill', 'bi-hourglass-split');
      if (label) label.textContent = 'Conversion en cours…';
    } else {
      icon?.classList.replace('bi-hourglass-split', 'bi-play-circle-fill');
      if (label) label.textContent = 'Lancer la conversion';
    }
  }

  function showProgressPanel() {
    if (!progressPanel) return;
    progressPanel.classList.remove('d-none');
    progressPanel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    errorBox?.classList.add('d-none');
  }

  function resetProgress() {
    if (progressFill) progressFill.style.width = '0%';
    if (progressPct)  progressPct.textContent  = '0%';
    if (progressChunks) progressChunks.textContent = '';
    if (progressDetail) progressDetail.textContent = 'Initialisation…';
    errorBox?.classList.add('d-none');
  }

  function updateProgress(pct, current, total, status) {
    const p = Math.min(Math.max(pct || 0, 0), 100);
    if (progressFill) progressFill.style.width = `${p}%`;
    if (progressPct)  progressPct.textContent  = `${p}%`;

    if (current && total) {
      if (progressChunks) {
        progressChunks.textContent = `Morceau ${current} / ${total}`;
      }
      if (progressDetail) {
        if (status === 'running') {
          progressDetail.textContent = `Synthèse vocale en cours — segment ${current} sur ${total}`;
        } else if (status === 'done') {
          progressDetail.textContent = 'Finalisation du fichier audio…';
        }
      }
    } else if (status === 'running' && progressDetail) {
      progressDetail.textContent = 'Téléchargement et extraction du texte…';
    }
  }

  function showError(msg) {
    if (!errorBox || !errorMsg) return;
    errorMsg.textContent = msg;
    errorBox.classList.remove('d-none');
    if (progressDetail) progressDetail.textContent = 'Échec de la conversion.';
    // Arrêter le shimmer
    if (progressFill) progressFill.style.animation = 'none';
  }

  function showInlineError(msg) {
    // Affiche brièvement une alerte Bootstrap en haut du formulaire
    const existing = document.getElementById('inlineAlert');
    if (existing) existing.remove();

    const alert = document.createElement('div');
    alert.id = 'inlineAlert';
    alert.className = 'alert alert-danger alert-dismissible fade show mb-3';
    alert.innerHTML = `
      <i class="bi bi-exclamation-triangle-fill me-2"></i>${msg}
      <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    form.prepend(alert);

    // Auto-dismiss après 5s
    setTimeout(() => {
      alert.classList.remove('show');
      setTimeout(() => alert.remove(), 300);
    }, 5000);
  }

});