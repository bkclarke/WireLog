/*
 * The wire move form's "Currently at" field: a <select data-shows-place="ID">
 * whose options carry data-place (forms.PlaceSelect) shows the chosen
 * option's place in the element with that ID. Listens on the document, so
 * it also works on forms loaded into the edit dialog. The form's location
 * starts at the chosen tension member's current one (data-location).
 */
document.addEventListener('change', function (e) {
    const select = e.target.closest ? e.target.closest('select[data-shows-place]') : null;
    if (!select) {
        return;
    }
    const target = document.getElementById(select.dataset.showsPlace);
    if (!target) {
        return;
    }
    const option = select.selectedOptions[0];
    const text = !option || !option.value ? 'Choose a tension member'
        : option.dataset.place || 'Nowhere yet (no moves recorded)';
    // A disabled input (includes/readonly_field.html), or plain text.
    if ('value' in target) {
        target.value = text;
    } else {
        target.textContent = text;
    }
    // Start the location at the tension member's current one.
    const location = select.form && select.form.elements.location;
    if (location && option && option.dataset.location) {
        location.value = option.dataset.location;
    }
});
