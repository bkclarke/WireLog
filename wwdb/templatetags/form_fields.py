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


TYPED_INPUTS = (forms.TextInput, forms.NumberInput, forms.EmailInput, forms.URLInput, forms.Textarea)


@register.filter
def control(field, label_placeholder=False):
    """The field's input with its Bootstrap class, and is-invalid when the
    field has errors (a red border, and what the edit dialog focuses).
    With label_placeholder, an empty box without a placeholder shows its
    label (as the generic Setup page always has)."""
    widget = field.field.widget
    if widget.is_hidden:
        return field.as_widget()
    classes = widget.attrs.get('class', '').split()
    base = _base_class(widget)
    if base not in classes:
        classes.insert(0, base)
    if field.errors:
        classes.append('is-invalid')
    attrs = {'class': ' '.join(classes)}
    if label_placeholder and isinstance(widget, TYPED_INPUTS) and not widget.attrs.get('placeholder'):
        attrs['placeholder'] = field.label
    return field.as_widget(attrs=attrs)


@register.filter
def is_checkbox(field):
    return isinstance(field.field.widget, forms.CheckboxInput)
