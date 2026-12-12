"""Draw form fields the Bootstrap way (includes/field.html)."""
from django import forms
from django import template

register = template.Library()


def _base_class(widget):
    if isinstance(widget, (forms.RadioSelect, forms.CheckboxSelectMultiple, forms.CheckboxInput)):
        return 'form-check-input'
    if isinstance(widget, forms.FileInput):
        return 'form-control-file'
    return 'form-control'


@register.filter
def control(field):
    """The field's input with its Bootstrap class, and is-invalid when the
    field has errors (a red border, and what the edit dialog focuses)."""
    widget = field.field.widget
    if widget.is_hidden:
        return field.as_widget()
    classes = widget.attrs.get('class', '').split()
    base = _base_class(widget)
    if base not in classes:
        classes.insert(0, base)
    if field.errors:
        classes.append('is-invalid')
    return field.as_widget(attrs={'class': ' '.join(classes)})


@register.filter
def is_checkbox(field):
    return isinstance(field.field.widget, forms.CheckboxInput)
