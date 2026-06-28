/* =============================================================
   analysis.js — Drag-drop upload, preview, analyse flow.
   ============================================================= */

(function () {
    'use strict';

    const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/bmp', 'image/webp'];
    const ALLOWED_EXTS = ['.jpg', '.jpeg', '.png', '.bmp', '.webp'];
    const MAX_BYTES = 25 * 1024 * 1024;

    // ── DOM refs ────────────────────────────────────────────
    const dropzone     = document.getElementById('dropzone');
    const fileInput    = document.getElementById('file-input');
    const previewWrap  = document.getElementById('preview-wrap');
    const previewImg   = document.getElementById('preview-img');
    const previewClear = document.getElementById('preview-clear');
    const fileInfo     = document.getElementById('file-info');
    const fileName     = document.getElementById('file-name');
    const fileSize     = document.getElementById('file-size');
    const fileType     = document.getElementById('file-type');
    const fileDim      = document.getElementById('file-dim');
    const analyseBtn   = document.getElementById('analyse-btn');
    const progressWrap = document.getElementById('progress-wrap');
    const progressFill = document.getElementById('progress-fill');
    const progressText = document.getElementById('progress-text');
    const resultEmpty  = document.getElementById('result-empty');
    const resultCard   = document.getElementById('result-card');
    const resultError  = document.getElementById('result-error');
    const errorText    = document.getElementById('error-text');
    const errorRetry   = document.getElementById('error-retry');
    const analyseAnother = document.getElementById('analyse-another');
    const openReport   = document.getElementById('open-report');

    // Verdict elements
    const verdictBanner   = document.getElementById('verdict-banner');
    const verdictIcon     = document.getElementById('verdict-icon');
    const verdictLabel    = document.getElementById('verdict-label');
    const verdictConf     = document.getElementById('verdict-confidence');
    const verdictPct      = document.getElementById('verdict-pct');
    const metaTime        = document.getElementById('meta-time');
    const metaEngines     = document.getElementById('meta-engines');
    const metaFindings    = document.getElementById('meta-findings');
    const resultHint      = document.getElementById('result-hint');

    let currentFile = null;
    let currentAnalysisId = null;

    // ── Helpers ─────────────────────────────────────────────
    function resetUI() {
        currentFile = null;
        currentAnalysisId = null;
        fileInput.value = '';
        previewWrap.classList.add('hidden');
        fileInfo.classList.add('hidden');
        analyseBtn.disabled = true;
        progressWrap.classList.add('hidden');
        progressFill.classList.remove('indeterminate');
        progressFill.style.width = '0%';
        resultEmpty.classList.remove('hidden');
        resultCard.classList.add('hidden');
        resultError.classList.add('hidden');
        if (resultHint) resultHint.textContent = 'awaiting analysis…';
    }

    function showError(msg) {
        resultEmpty.classList.add('hidden');
        resultCard.classList.add('hidden');
        resultError.classList.remove('hidden');
        errorText.textContent = msg;
    }

    function validateFile(file) {
        if (!file) return 'No file selected.';
        if (!ALLOWED_TYPES.includes(file.type)) {
            return `Unsupported type "${file.type || 'unknown'}". Allowed: JPG, PNG, BMP, WEBP.`;
        }
        if (file.size > MAX_BYTES) {
            return `File too large (${(file.size / 1024 / 1024).toFixed(1)} MB). Max 25 MB.`;
        }
        if (file.size === 0) return 'File is empty.';
        return null;
    }

    function acceptFile(file) {
        const err = validateFile(file);
        if (err) {
            DF.toast(err, 'error');
            return;
        }

        currentFile = file;
        const url = URL.createObjectURL(file);

        // Preview
        previewImg.src = url;
        previewImg.onload = () => {
            fileDim.textContent = `${previewImg.naturalWidth} × ${previewImg.naturalHeight} px`;
        };
        previewWrap.classList.remove('hidden');

        // File info
        fileName.textContent = file.name;
        fileSize.textContent = DF.fmtBytes(file.size / 1024);
        fileType.textContent = (file.type || 'unknown').replace('image/', '').toUpperCase();
        fileInfo.classList.remove('hidden');

        analyseBtn.disabled = false;
        analyseBtn.textContent = '🔍 Analyse Image';
    }

    // ── Dropzone events ─────────────────────────────────────
    dropzone.addEventListener('click', () => fileInput.click());
    dropzone.addEventListener('keydown', e => {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            fileInput.click();
        }
    });

    ['dragenter', 'dragover'].forEach(evt => {
        dropzone.addEventListener(evt, e => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.add('dragover');
        });
    });

    ['dragleave', 'drop'].forEach(evt => {
        dropzone.addEventListener(evt, e => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.remove('dragover');
        });
    });

    dropzone.addEventListener('drop', e => {
        const files = e.dataTransfer?.files;
        if (files && files[0]) acceptFile(files[0]);
    });

    fileInput.addEventListener('change', e => {
        if (e.target.files[0]) acceptFile(e.target.files[0]);
    });

    previewClear.addEventListener('click', resetUI);
    errorRetry.addEventListener('click', () => {
        resultError.classList.add('hidden');
        resultEmpty.classList.remove('hidden');
    });
    analyseAnother.addEventListener('click', resetUI);

    // ── Analyse ─────────────────────────────────────────────
    analyseBtn.addEventListener('click', async () => {
        if (!currentFile) return;

        analyseBtn.disabled = true;
        analyseBtn.textContent = '⏳  Analysing…';
        progressWrap.classList.remove('hidden');
        progressFill.classList.add('indeterminate');
        progressText.textContent = 'Running three-engine ensemble…';
        if (resultHint) resultHint.textContent = 'analysing…';

        const formData = new FormData();
        formData.append('image', currentFile);

        try {
            const t0 = performance.now();
            const data = await DF.api('/api/analyse', {
                method: 'POST',
                body: formData,
            });
            const elapsed = ((performance.now() - t0) / 1000).toFixed(2);

            progressFill.classList.remove('indeterminate');
            progressFill.style.width = '100%';
            progressText.textContent = `Done in ${elapsed}s`;

            renderResult(data.entry);
            DF.toast('Analysis complete!', 'success');
        } catch (err) {
            progressFill.classList.remove('indeterminate');
            progressWrap.classList.add('hidden');
            analyseBtn.disabled = false;
            analyseBtn.textContent = '🔍 Analyse Image';
            showError(err.message || 'Analysis failed.');
            DF.toast(err.message || 'Analysis failed.', 'error');
        }
    });

    // ── Render ──────────────────────────────────────────────
    function renderResult(entry) {
        currentAnalysisId = entry.id;
        const fakePct = entry.fake_pct;
        const cls = DF.verdictClass(fakePct);

        verdictBanner.className = `verdict-banner verdict-${cls}`;
        verdictIcon.textContent = cls === 'fake' ? '🔴' : cls === 'uncertain' ? '🟡' : '✅';
        verdictLabel.textContent = entry.verdict;
        verdictConf.textContent  = `Confidence · ${entry.confidence}`;
        verdictPct.textContent   = `${fakePct.toFixed(1)}%`;

        metaTime.textContent     = DF.fmtTime(entry.processing_time_sec);
        metaEngines.textContent  = (entry.engines_available.siglip ? 'SigLIP ' : '') +
                                   (entry.engines_available.vit ? 'ViT ' : '') + 'Forensics';
        metaFindings.textContent = (entry.findings || []).length + ' items';

        if (resultHint) resultHint.textContent = 'analysed just now';

        openReport.href = `/report/${entry.id}`;

        resultEmpty.classList.add('hidden');
        resultError.classList.add('hidden');
        resultCard.classList.remove('hidden');

        analyseBtn.disabled = false;
        analyseBtn.textContent = '🔍 Analyse Image';
    }
})();