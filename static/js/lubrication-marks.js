/*
 * The lubrication form's meter marks and length lubed keep each other up
 * to date. Lubing usually runs from the wet end toward the dry end:
 *   - changing the start or end mark sets the length to the span between;
 *   - changing the length moves the start mark that far from the end mark,
 *     toward the dry end (the end mark starts at the wet end tag);
 *   - choosing a tension member starts an empty end mark at its wet end.
 * The tension member options carry data-wet and data-dry (forms.LubricationForm).
 * Listens on the document, so it also works in the edit dialog.
 */
(function () {
    'use strict';

    function number(input) {
        const value = parseFloat(input.value);
        return isNaN(value) ? null : value;
    }

    function fields(form) {
        const f = form && form.elements;
        if (!f || !f.lubestartmetermark || !f.lubeendmetermark || !f.lubelength) return null;
        return {start: f.lubestartmetermark, end: f.lubeendmetermark, length: f.lubelength, wire: f.wire};
    }

    function tags(f) {
        const option = f.wire && f.wire.selectedOptions[0];
        if (!option) return null;
        const wet = parseFloat(option.dataset.wet), dry = parseFloat(option.dataset.dry);
        return isNaN(wet) || isNaN(dry) ? null : {wet: wet, dry: dry};
    }

    document.addEventListener('input', function (e) {
        const f = fields(e.target.form);
        if (!f) return;
        if (e.target === f.start || e.target === f.end) {
            const start = number(f.start), end = number(f.end);
            if (start !== null && end !== null) f.length.value = Math.abs(end - start);
        } else if (e.target === f.length) {
            const length = number(f.length), t = tags(f);
            if (length === null) return;
            if (number(f.end) === null && t) f.end.value = t.wet;
            const end = number(f.end);
            if (end === null) return;
            // Toward the dry end: down if the marks rise toward the wet end.
            const towardDry = !t || t.dry <= t.wet ? -1 : 1;
            f.start.value = end + towardDry * length;
        }
    });

    document.addEventListener('change', function (e) {
        const f = fields(e.target.form);
        if (!f || e.target !== f.wire) return;
        const t = tags(f);
        if (t && number(f.end) === null) f.end.value = t.wet;
    });
})();
