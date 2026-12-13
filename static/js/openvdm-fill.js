/*
 * The cruise form's "Fill in from OpenVDM" (wwdb/includes/openvdm_fill.html).
 *
 * When the panel appears, on the add or edit page or in the shared dialog, it loads OpenVDM's
 * cruises (views.cruise_openvdm_cruises). Adding, the current cruise is chosen, and cruises
 * WireLog already has can't be. Editing, the cruise's own ID is chosen. "Fill in" loads that
 * cruise's config (views.cruise_openvdm_config) and puts each value OpenVDM has into the form,
 * to check before saving; nothing is saved until then.
 */
(function () {
    function status(panel, text, kind) {
        const el = panel.querySelector('[data-openvdm-status]');
        el.textContent = text;
        el.className = 'form-text ' + (kind === 'error' ? 'text-danger' : kind === 'ok' ? 'text-success' : 'text-muted');
    }

    function errorFrom(response) {
        return response.json().then(function (data) {
            return data.error || ('OpenVDM could not be read (' + response.status + ').');
        }, function () {
            return 'OpenVDM could not be read (' + response.status + ').';
        });
    }

    function load(panel) {
        panel.dataset.loaded = 'true';
        const select = panel.querySelector('select');
        const button = panel.querySelector('[data-openvdm-fill-button]');
        const editing = panel.dataset.editing === 'true';
        const own = panel.dataset.cruiseId;
        fetch(panel.dataset.cruisesUrl, {credentials: 'same-origin'}).then(function (response) {
            if (!response.ok) {
                return errorFrom(response).then(function (text) {
                    select.innerHTML = '<option>OpenVDM unavailable</option>';
                    status(panel, text, 'error');
                });
            }
            return response.json().then(function (data) {
                if (data.error) {
                    select.innerHTML = '<option>OpenVDM unavailable</option>';
                    status(panel, data.error, 'error');
                    return;
                }
                select.innerHTML = '';
                let chosen = null;
                data.cruises.forEach(function (cruise) {
                    const option = document.createElement('option');
                    option.value = cruise.id;
                    let label = cruise.id;
                    if (cruise.current) label += ' (current cruise)';
                    if (cruise.in_wirelog && !(editing && cruise.id === own)) {
                        label += ' (already in WireLog)';
                        option.disabled = !editing;
                    }
                    option.textContent = label;
                    select.appendChild(option);
                    if (chosen === null && !option.disabled && (editing ? cruise.id === own : true)) {
                        chosen = cruise.id;
                    }
                });
                if (!data.cruises.length) {
                    select.innerHTML = '<option>No cruises in OpenVDM</option>';
                    return;
                }
                if (editing && chosen === null) {
                    // Not in OpenVDM: nothing to refresh it from
                    const option = document.createElement('option');
                    option.textContent = (own || 'This cruise') + ' is not in OpenVDM';
                    option.value = '';
                    select.insertBefore(option, select.firstChild);
                    chosen = '';
                }
                if (chosen === null) {
                    const option = document.createElement('option');
                    option.textContent = 'Every OpenVDM cruise is already in WireLog';
                    option.value = '';
                    select.insertBefore(option, select.firstChild);
                    chosen = '';
                }
                select.value = chosen;
                select.disabled = false;
                button.disabled = !select.value;
            });
        }).catch(function () {
            select.innerHTML = '<option>OpenVDM unavailable</option>';
            status(panel, 'The server could not be reached.', 'error');
        });
    }

    function fill(panel) {
        const select = panel.querySelector('select');
        const button = panel.querySelector('[data-openvdm-fill-button]');
        const form = panel.closest('form');
        const id = select.value;
        if (!id) return;
        button.disabled = true;
        status(panel, 'Reading ' + id + ' from OpenVDM…');
        const url = panel.dataset.configUrl + '?id=' + encodeURIComponent(id);
        fetch(url, {credentials: 'same-origin'}).then(function (response) {
            if (!response.ok) {
                return errorFrom(response).then(function (text) { status(panel, text, 'error'); });
            }
            return response.json().then(function (data) {
                if (data.error) {
                    status(panel, data.error, 'error');
                    return;
                }
                Object.keys(data.fields).forEach(function (name) {
                    // A date picker keeps the value in a hidden input with the name, and shows
                    // it in a box marked data-name: fill both
                    form.querySelectorAll('[name="' + name + '"], [data-name="' + name + '"]').forEach(function (input) {
                        input.value = data.fields[name];
                        input.dispatchEvent(new Event('change', {bubbles: true}));
                    });
                });
                status(panel, 'Filled in from OpenVDM\'s ' + id + ': check it, then save.', 'ok');
            });
        }).catch(function () {
            status(panel, 'The server could not be reached.', 'error');
        }).finally(function () {
            button.disabled = !select.value;
        });
    }

    function loadAll() {
        document.querySelectorAll('[data-openvdm-fill]:not([data-loaded])').forEach(load);
    }

    document.addEventListener('click', function (event) {
        const button = event.target.closest('[data-openvdm-fill-button]');
        if (button) fill(button.closest('[data-openvdm-fill]'));
    });
    document.addEventListener('change', function (event) {
        if (event.target.matches('[data-openvdm-fill] select')) {
            event.target.closest('[data-openvdm-fill]').querySelector('[data-openvdm-fill-button]').disabled =
                !event.target.value;
        }
    });
    // On the page itself, and each time the shared dialog shows the form
    document.addEventListener('DOMContentLoaded', function () {
        loadAll();
        new MutationObserver(loadAll).observe(document.body, {childList: true, subtree: true});
    });
})();
