/**
 * SmartFit AI Global Client Helpers
 */
(function () {
  'use strict';

  // Auto-dismiss transient alerts after 6 seconds if marked
  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.alert-auto-dismiss').forEach((el) => {
      setTimeout(() => {
        el.style.transition = 'opacity 0.35s ease';
        el.style.opacity = '0';
        setTimeout(() => el.remove(), 360);
      }, 6000);
    });
  });
})();
