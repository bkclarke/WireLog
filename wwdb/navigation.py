"""Sections shown as tabs under the header.

Each section is one header link; its pages are the tabs. The header link
opens the first tab. To add a page to a section, add its URL name here.
"""

from django.urls import NoReverseMatch, reverse

SECTIONS = [
    ('configuration', 'Configuration', [
        ('cruiseconfigurehome', 'Cruises'),
        ('operatorlist', 'Operators'),
        ('deploymentlist', 'Deployments'),
        ('winchlist', 'Winches'),
        ('swtlist', 'Factors of safety'),
    ]),
    ('maintenance', 'Maintenance', [
        ('cutbackreterminationlist', 'Cutbacks/reterminations'),
        ('calibrationlist', 'Calibrations'),
        ('breaktestlist', 'Break tests'),
        ('lubricationlist', 'Lubrications'),
    ]),
    ('inventories', 'Inventories', [
        ('wirelist', 'Tension members'),
        ('wireropedatalist', 'Wire types'),
        ('locationlist', 'Locations'),
        ('wirelocationlist', 'Wire location changes'),
    ]),
    ('system', 'System', [
        ('logging_status', 'Logging status'),
        ('servicestatus', 'Service status'),
        ('logging_configuration', 'Logging configuration'),
    ]),
]


def section_nav(request):
    """Template context: `sections` for the header links, and
    `current_section` (with its tabs) when the page is one of the tabs."""
    match = getattr(request, 'resolver_match', None)
    url_name = match.url_name if match else None

    sections = {}
    current = None
    for key, title, tabs in SECTIONS:
        try:
            tab_list = [
                {'url': reverse(name), 'label': label, 'active': name == url_name}
                for name, label in tabs
            ]
        except NoReverseMatch:
            continue
        section = {'key': key, 'title': title, 'url': tab_list[0]['url'], 'tabs': tab_list}
        sections[key] = section
        if any(tab['active'] for tab in tab_list):
            current = section

    return {'sections': sections, 'current_section': current}
