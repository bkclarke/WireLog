/*
 * Show an element only while a form field has a given value:
 *
 *   <div data-show-when="end=dry">...</div>
 *
 * shows the div only while the field named "end" in the same form (radio
 * buttons or a select) is "dry". Works for forms the edit dialog loads
 * later, too.
 */
(function () {
    'use strict';

    function currentValue(form, name) {
        const checked = form.querySelector(`input[name="${name}"]:checked`);
        if (checked) return checked.value;
        const field = form.querySelector(`select[name="${name}"], input[name="${name}"]:not([type=radio])`);
        return field ? field.value : '';
    }

    function update(root) {
        root.querySelectorAll('[data-show-when]').forEach(function (el) {
            const form = el.closest('form');
            if (!form) return;
            const [name, value] = el.dataset.showWhen.split('=');
            const hide = currentValue(form, name) !== value;
            if (el.hidden !== hide) el.hidden = hide;
        });
    }

    document.addEventListener('change', function (e) {
        if (e.target.form) update(e.target.form);
    });
    document.addEventListener('DOMContentLoaded', function () {
        update(document);
        new MutationObserver(function () { update(document); })
            .observe(document.body, {childList: true, subtree: true});
    });
})();
