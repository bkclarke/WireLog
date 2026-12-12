/*
 * The browser's own checks (required, min, max, ...) reported like the
 * server's (includes/field.html): no pop-up bubble, but a red border on the
 * field and the message under it. Also in the edit dialog, whose Save runs
 * form.reportValidity(). The first invalid field of a check gets the focus.
 * The message goes when the field becomes valid.
 */
(function () {
    'use strict';

    let focusedThisCheck = false;

    // Where the message goes: the field's error box (the server's, or one
    // made here) after the field, or after its input group (date pickers).
    function errorBox(el) {
        const id = (el.id || el.name) + '_error';
        let box = document.getElementById(id);
        if (!box) {
            box = document.createElement('div');
            box.id = id;
            const anchor = el.closest('.input-group, .form-check') || el;
            anchor.insertAdjacentElement('afterend', box);
        }
        el.setAttribute('aria-describedby', id);
        return box;
    }

    document.addEventListener('invalid', function (e) {
        const el = e.target;
        if (!el.matches || !el.matches('input, select, textarea')) return;
        e.preventDefault();  // No bubble.
        el.classList.add('is-invalid');
        el.setAttribute('aria-invalid', 'true');
        const box = errorBox(el);
        box.innerHTML = '';
        box.dataset.browser = 'true';
        const line = document.createElement('div');
        line.className = 'invalid-feedback d-block';
        line.textContent = el.validationMessage;
        box.appendChild(line);
        if (!focusedThisCheck) {
            focusedThisCheck = true;
            el.focus();
            setTimeout(function () { focusedThisCheck = false; }, 0);
        }
    }, true);

    function clearIfValid(e) {
        const el = e.target;
        if (!el.classList || !el.classList.contains('is-invalid') || !el.checkValidity) return;
        // Server messages (e.g. a tag out of range) stay until the next save;
        // only the browser's own message is cleared as soon as it is met.
        const box = document.getElementById((el.id || el.name) + '_error');
        const fromBrowser = box && box.dataset.browser === 'true';
        if (el.validity.valid && (fromBrowser || !box)) {
            el.classList.remove('is-invalid');
            el.removeAttribute('aria-invalid');
            if (box) box.innerHTML = '';
        }
    }
    document.addEventListener('input', clearIfValid);
    document.addEventListener('change', clearIfValid);
})();
