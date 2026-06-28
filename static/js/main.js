/* =============================================================
   main.js — Shared helpers + nav status indicator.
   ============================================================= */

const DF = (() => {

    // ── Toast notifications ─────────────────────────────────
    function toast(message, type = 'info', duration = 3500) {
        const container = document.getElementById('toast-container');
        if (!container) return;
        const el = document.createElement('div');
        el.className = `toast toast--${type}`;
        el.textContent = message;
        container.appendChild(el);
        setTimeout(() => {
            el.style.transition = 'opacity 240ms';
            el.style.opacity = '0';
            setTimeout(() => el.remove(), 240);
        }, duration);
    }

    // ── Fetch helpers ───────────────────────────────────────
    async function api(path, opts = {}) {
        const res = await fetch(path, opts);
        const ct  = res.headers.get('content-type') || '';
        const data = ct.includes('application/json') ? await res.json() : await res.text();
        if (!res.ok) {
            const err = new Error((data && data.error) || `HTTP ${res.status}`);
            err.status = res.status;
            err.data   = data;
            throw err;
        }
        return data;
    }

    // ── Format helpers ──────────────────────────────────────
    function fmtBytes(kb) {
        if (kb < 1024) return `${kb.toFixed(1)} KB`;
        return `${(kb / 1024).toFixed(2)} MB`;
    }
    function fmtPct(n) { return `${(n * 100).toFixed(1)}%`; }
    function fmtTime(s) { return `${s.toFixed(2)}s`; }
    function escapeHtml(s) {
        return String(s).replace(/[&<>"']/g, c => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
        }[c]));
    }

    // ── Verdict classification ──────────────────────────────
    function verdictClass(fakePct) {
        if (fakePct >= 55) return 'fake';
        if (fakePct >= 38) return 'uncertain';
        return 'real';
    }

    // ── Nav status indicator ────────────────────────────────
    async function refreshNavStatus() {
        const el = document.getElementById('nav-status');
        if (!el) return;
        try {
            const data = await api('/api/health');
            const dot  = el.querySelector('.status-dot');
            const txt  = el.querySelector('.status-text');
            const engines = [];
            if (data.engines.siglip) engines.push('SigLIP');
            if (data.engines.vit)    engines.push('ViT');
            engines.push('Forensics');
            txt.textContent = `Engines: ${engines.join(' + ')}`;
            dot.classList.remove('status-dot--loading', 'status-dot--warn');
            dot.classList.add(data.engines.siglip && data.engines.vit
                ? 'status-dot--ok'
                : 'status-dot--warn');
        } catch (err) {
            const txt = el.querySelector('.status-text');
            txt.textContent = 'Offline';
        }
    }

    // ── Init ────────────────────────────────────────────────
    document.addEventListener('DOMContentLoaded', () => {
        refreshNavStatus();
        // Refresh nav status every 30s
        setInterval(refreshNavStatus, 30000);
    });

    return { toast, api, fmtBytes, fmtPct, fmtTime, escapeHtml, verdictClass };
})();

window.DF = DF;