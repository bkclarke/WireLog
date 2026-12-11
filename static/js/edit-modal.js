/*
 * Shared add/edit dialog. Markup: #editModal in wwdb/templates/wwdb/base.html.
 *
 * Clicking anything with a data-form-url (the Actions column's pencil, the
 * pages' Add buttons) loads that URL, an ordinary add or edit page, and shows
 * the page's <form data-modal-form> in the dialog, without its submit
 * buttons or anything marked data-modal-hide. data-title sets the dialog
 * title. Save posts the form in the background:
 *   - a redirect means the record was saved: the page reloads, or, if the
 *     button has data-follow-redirect, goes to the page the server
 *     redirected to (e.g. the next step after creating a calibration);
 *   - a page with a form means the input was rejected, so the dialog shows
 *     that form again with its error messages;
 *   - anything else is reported in the dialog.
 * Without JavaScript the add and edit pages still work on their own.
 *
 * It also keeps the current Bootstrap tab in the address (#tab-id), so a
 * reload after saving returns to the same tab.
 */
$(function () {
    // ---- Keep the open tab across reloads ---------------------------------
    const tabLinks = 'a[data-toggle="tab"], a[data-toggle="pill"]';
    if (location.hash) {
        const $link = $(tabLinks).filter('[href="' + location.hash + '"]');
        if ($link.length) {
            $link.tab('show');
        }
    }
    $(document).on('shown.bs.tab', tabLinks, function (e) {
        history.replaceState(null, '', e.target.getAttribute('href'));
    });

    // ---- Edit dialog -------------------------------------------------------
    const modalEl = document.getElementById('editModal');
    if (!modalEl) {
        return;
    }
    const editModal = new bootstrap.Modal(modalEl);
    const $title = $('#editModalLabel');
    const $body = $('#editModalBody');
    const $save = $('#editModalSave');
    const isSuperUser = modalEl.dataset.isSuperuser === 'true';
    let editUrl = null;
    let followRedirect = false;

    function showMessage(text, kind) {
        $save.prop('disabled', true);
        $body.empty().append(
            $('<div>').addClass('alert mb-0 alert-' + (kind || 'danger')).text(text));
    }

    function showLoading() {
        $save.prop('disabled', true);
        $body.html('<div class="text-center text-muted py-4">' +
                   '<span class="spinner-border spinner-border-sm mr-2" role="status"></span>' +
                   'Loading…</div>');
    }

    // Put the edit page's form into the dialog. Returns false if it has none.
    function showForm(html) {
        const doc = new DOMParser().parseFromString(html, 'text/html');
        const source = doc.querySelector('form[data-modal-form]');
        if (!source) {
            return false;
        }
        const form = document.importNode(source, true);
        form.id = 'editModalForm';
        // action="" means "this page": in the dialog that is the edit URL.
        if (!form.getAttribute('action')) {
            form.setAttribute('action', editUrl);
        }
        // The dialog's own Save and Cancel buttons replace the page's submit
        // buttons and anything the page marks with data-modal-hide.
        form.querySelectorAll('[type="submit"], [data-modal-hide]').forEach(function (el) {
            el.remove();
        });
        $body.empty().append(form);
        $body.find('[data-toggle="tooltip"]').tooltip();
        $save.prop('disabled', false);
        const first = form.querySelector('.is-invalid, input:not([type="hidden"]), select, textarea');
        if (first) {
            first.focus();
        }
        return true;
    }

    function messageFrom(text) {
        try {
            return JSON.parse(text).message || null;
        } catch (e) {
            return null;
        }
    }

    $(document).on('click', '[data-form-url]', function (e) {
        e.preventDefault();
        const adminMessage = this.dataset.adminMessage;
        if (adminMessage && !isSuperUser) {
            alert(adminMessage);
            return;
        }
        editUrl = this.dataset.formUrl;
        followRedirect = 'followRedirect' in this.dataset;
        $title.text(this.dataset.title || 'Edit');
        showLoading();
        editModal.show();

        fetch(editUrl, {credentials: 'same-origin'})
            .then(function (response) {
                return response.text().then(function (text) {
                    if (!response.ok) {
                        showMessage(messageFrom(text) ||
                                    'This record could not be opened (' + response.status + ').');
                    } else if (!showForm(text)) {
                        showMessage('This record could not be opened for editing.');
                    }
                });
            })
            .catch(function () {
                showMessage('The server could not be reached.');
            });
    });

    function save() {
        const form = document.getElementById('editModalForm');
        if (!form || !form.reportValidity()) {
            return;
        }
        $save.prop('disabled', true);
        fetch(form.getAttribute('action'), {
            method: 'POST',
            body: new FormData(form),
            credentials: 'same-origin',
        })
            .then(function (response) {
                // Saved: the add and edit views redirect after a successful
                // save (fetch follows it). A redirect to the login page means
                // the session expired instead.
                if (response.redirected && !/\/accounts\/login\//.test(response.url)) {
                    editModal.hide();
                    if (followRedirect) {
                        location.href = response.url;
                    } else {
                        location.reload();
                    }
                    return;
                }
                if (response.redirected) {
                    showMessage('Your session has expired. Log in again, then retry; ' +
                                'the changes were not saved.');
                    return;
                }
                return response.text().then(function (text) {
                    if (response.ok && showForm(text)) {
                        return;  // Rejected input: the form now shows why.
                    }
                    showMessage(messageFrom(text) ||
                                'The changes could not be saved (' + response.status + ').');
                });
            })
            .catch(function () {
                showMessage('The server could not be reached; the changes were not saved.');
            });
    }

    $save.on('click', save);
    // Pressing Enter in a field submits the form: save it the same way.
    $body.on('submit', 'form', function (e) {
        e.preventDefault();
        save();
    });

    // Drop the form when the dialog closes, so nothing stale is shown next time.
    $(modalEl).on('hidden.bs.modal', function () {
        $body.empty();
    });
});
