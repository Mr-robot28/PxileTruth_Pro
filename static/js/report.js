/* =============================================================
   report.js — Tiny enhancement script for the report page.
   Currently: animates bars on scroll-into-view.
   ============================================================= */

(function () {
    'use strict';

    if (!('IntersectionObserver' in window)) return;

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const el = entry.target;
                const w  = el.dataset.width || el.style.width;
                el.style.width = '0%';
                requestAnimationFrame(() => {
                    el.style.transition = 'width 700ms ease';
                    el.style.width = w;
                });
                observer.unobserve(el);
            }
        });
    }, { threshold: 0.3 });

    document.querySelectorAll('.cat-row-fill, .engine-bar-fill, .module-bar-fill').forEach(el => {
        const w = el.style.width;
        el.dataset.width = w;
        observer.observe(el);
    });
})();