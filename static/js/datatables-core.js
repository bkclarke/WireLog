// datatables-core.js
window.initFixedHeaderTable = function (selector, options = {}) {
    const navbarHeight = $('.navbar').outerHeight() || 0;

    const defaultOptions = {
        responsive: true,
        scrollX: true,
        fixedHeader: {
            header: true,
            headerOffset: navbarHeight
        }
    };

    const table = $(selector).DataTable(
        $.extend(true, {}, defaultOptions, options)
    );

    // Update headerOffset on window resize
    $(window).on('resize', function () {
        table.fixedHeader.headerOffset($('.navbar').outerHeight() || 0);
    });

    return table;
};


// Layout and labels shared by every table:
// - the filter box sits above the table, left, with "Filter" as its
//   placeholder instead of a "Search:" label, and the page's Add buttons
//   (.table-actions) on the same row, right;
// - "Show N entries" sits below the table on the left, with the page
//   buttons on the right;
// - no "Showing x to y of z entries" line.
// Tables can still override these in their own options.
$.extend(true, $.fn.dataTable.defaults, {
    dom: "<'dt-top'f>rt<'dt-bottom'lp>",
    info: false,
    language: {
        search: '',
        searchPlaceholder: 'Filter'
    }
});

// Hide "Show N entries" and the page buttons while the whole table fits on
// the smallest page size (10 rows), so short lists are not cluttered with
// "Previous 1 Next". Uses the unfiltered row count, so the controls do not
// jump in and out while someone types in the filter box.
$(document).on('draw.dt', function (e, settings) {
    if (!settings.oFeatures.bPaginate) {
        return;
    }
    const menu = settings.aLengthMenu;
    const sizes = (Array.isArray(menu[0]) ? menu[0] : menu).filter(function (n) { return n > 0; });
    const smallest = sizes.length ? Math.min.apply(null, sizes) : settings._iDisplayLength;
    const fits = settings.fnRecordsTotal() <= smallest;
    $(settings.nTableWrapper)
        .find('.dataTables_length, .dataTables_paginate')
        .toggle(!fits);
});

// Move the table's Add buttons into the row with the filter box. A page
// marks them with <div class="table-actions"> above the table; the nearest
// one before the table, in the same tab, belongs to it. Without a table
// (an empty list that shows a message instead) they stay where they are.
$(document).on('init.dt', function (e, settings) {
    const wrapper = settings.nTableWrapper;
    const $top = $(wrapper).find('.dt-top').first();
    if (!$top.length) {
        return;
    }
    const tab = $(wrapper).closest('.tab-pane')[0];
    const actions = $('.table-actions').filter(function () {
        return !$(this).closest('.dt-top').length &&
            $(this).closest('.tab-pane')[0] === tab &&
            (this.compareDocumentPosition(wrapper) & Node.DOCUMENT_POSITION_FOLLOWING);
    }).last();
    $top.append(actions);
});

// The filter box no longer has a visible label, so give it a name that
// screen readers announce.
$(document).on('init.dt', function (e, settings) {
    $(settings.nTableWrapper)
        .find('.dataTables_filter input')
        .attr('aria-label', 'Filter table');
});
