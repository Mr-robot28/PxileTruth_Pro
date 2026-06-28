/* =============================================================
   history.js — Live search + clear-all for the history table.
   ============================================================= */

(function () {
    'use strict';

    const search = document.getElementById('history-search');
    const clear  = document.getElementById('history-clear');
    const tbody  = document.getElementById('history-tbody');

    if (search && tbody) {
        search.addEventListener('input', () => {
            const q = search.value.trim().toLowerCase();
            const rows = tbody.querySelectorAll('tr');
            rows.forEach(row => {
                const text = row.textContent.toLowerCase();
                row.style.display = text.includes(q) ? '' : 'none';
            });
        });
    }

    if (clear) {
        clear.addEventListener('click', async () => {
            if (!confirm('Delete ALL history entries? This cannot be undone.')) return;
            try {
                await DF.api('/api/history', { method: 'DELETE' });
                DF.toast('History cleared.', 'success');
                // Reload the page so the table disappears / refreshes
                setTimeout(() => location.reload(), 600);
            } catch (err) {
                DF.toast('Failed to clear: ' + err.message, 'error');
            }
        });
    }
})();