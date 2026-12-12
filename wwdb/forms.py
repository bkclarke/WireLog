from django import forms
from django.forms import ModelForm
from .models import *
from bootstrap_datepicker_plus.widgets import DatePickerInput, DateTimePickerInput
from django.forms.widgets import HiddenInput
from datetime import datetime
from django.core.exceptions import ValidationError
from django.forms import modelformset_factory
from django.utils import timezone
from django.db.models import Q


def active_wires(instance=None, field='wire'):
    """Tension members to offer in a form: the active ones, plus the
    record's own when editing one for a retired tension member."""
    choices = Q(status=True)
    current = getattr(instance, f'{field}_id', None) if instance is not None else None
    if current is not None:
        choices |= Q(pk=current)
    return Wire.objects.filter(choices)


CAST_WIDGETS = {
    'startdate': DateTimePickerInput(),
    'enddate': DateTimePickerInput(),
    'startoperator': forms.Select(attrs={'class': 'form-control'}),
    'endoperator': forms.Select(attrs={'class': 'form-control'}),
    'deploymenttype': forms.Select(attrs={'class': 'form-control'}),
    'winch': forms.Select(attrs={'class': 'form-control'}),
    'wire': forms.Select(attrs={'class': 'form-control'}),
    'maxtension': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
    'maxpayout': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
    'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Notes'}),
}
CAST_LABELS = {
    'maxtension': 'Max tension (lbf)',
    'maxpayout': 'Max payout (m)',
}


class CastForm(ModelForm):
    """What the cast forms share (laid out by casts/cast_fields.html):
    operators, winches and deployment types limited to active ones (plus
    the cast's own, when editing an old cast), notes as a text area, and
    an end time after the start time."""

    # Checkboxes: the model's fields allow "unknown", which a plain
    # BooleanField would otherwise show as a three-way list.
    wirerinse = forms.BooleanField(required=False, label='Wire rinse',
                                   widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}))
    flagforreview = forms.BooleanField(required=False, label='Flag for review',
                                       widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}))

    ACTIVE_ONLY = {
        'startoperator': WinchOperator,
        'endoperator': WinchOperator,
        'winch': Winch,
        'deploymenttype': DeploymentType,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, model in self.ACTIVE_ONLY.items():
            if name not in self.fields:
                continue
            choices = Q(status=True)
            current = getattr(self.instance, f'{name}_id', None)
            if current is not None:
                choices |= Q(pk=current)
            self.fields[name].queryset = model.objects.filter(choices)
        if 'wire' in self.fields:
            self.fields['wire'].queryset = active_wires(self.instance)
        for name in ('wirerinse', 'flagforreview'):
            if name in self.fields:
                self.fields[name].initial = bool(getattr(self.instance, name, False))

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('startdate', self.instance.startdate)
        end = cleaned.get('enddate')
        if start and end and end < start:
            self.add_error('enddate', 'The end must be after the start.')
        return cleaned


class StartCastForm(CastForm):
    """Start cast. A blank start time means now."""

    class Meta:
        model = Cast
        fields = ['startdate', 'startoperator', 'deploymenttype', 'winch', 'flagforreview', 'notes']
        widgets = CAST_WIDGETS
        labels = {'startoperator': 'Operator', 'startdate': 'Start time'}
        help_texts = {'startdate': 'Leave blank to use the time you press Start cast.'}


class EndCastForm(CastForm):
    """End cast. A blank end time means now."""

    class Meta:
        model = Cast
        fields = ['enddate', 'endoperator', 'wirerinse', 'flagforreview', 'notes']
        widgets = CAST_WIDGETS
        labels = {'endoperator': 'Operator', 'enddate': 'End time'}
        help_texts = {'enddate': 'Leave blank to use the time you press End cast.'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Blank, so that a blank end means "now" even when ending again.
        self.initial['enddate'] = None


class StartEndCastForm(CastForm):
    """A past cast: max tension and payout are worked out from the logged
    data (views.caststartend)."""

    class Meta:
        model = Cast
        fields = ['startdate', 'startoperator', 'enddate', 'endoperator',
                  'deploymenttype', 'winch', 'wirerinse', 'flagforreview', 'notes']
        widgets = CAST_WIDGETS
        labels = CAST_LABELS

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('startdate', 'enddate', 'startoperator', 'endoperator'):
            self.fields[name].required = True


class ManualCastForm(StartEndCastForm):
    """A cast with its max tension and payout entered by hand: nothing is
    worked out."""

    class Meta(StartEndCastForm.Meta):
        fields = ['startdate', 'startoperator', 'enddate', 'endoperator',
                  'deploymenttype', 'winch', 'wire', 'maxtension', 'maxpayout',
                  'wirerinse', 'flagforreview', 'notes']


class EditCastForm(StartEndCastForm):
    """Edit cast: the cast's wire, length and duration are worked out again
    (views.castedit). The end can stay blank: the cast may not have ended."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['enddate'].required = False
        self.fields['endoperator'].required = False


class EditFactorofSafetyForm(ModelForm):
  
    class Meta:
        model = Wire
  
        fields = [
            'factorofsafety',
        ]

class EditWinchStatusForm(ModelForm):
  
    class Meta:
        model = Winch
  
        fields = [
            'status',
        ]
        
class EditOperatorStatusForm(ModelForm):
  
    class Meta:
        model = WinchOperator
  
        fields = [
            'name',
            'status',
        ]

class EditDeploymentStatusForm(ModelForm):
  
    class Meta:
        model = DeploymentType
  
        fields = [
            'status',
        ]

class AddDeploymentForm(ModelForm):

    class Meta:
        model = DeploymentType
        fields = [
            'name',
            'equipment',
            'notes',
            'status',
        ]

class EditCruiseForm(ModelForm):
  
    class Meta:
        model = Cruise
  
        fields = [
            'number',
            'startdate',
            'enddate',
        ]
 
        widgets = {
                    "number": forms.TextInput(
                    attrs={
                    "class": "form-control",
                    "style": "max-width: 100%; align: center;",
                    "placeholder": "Cruise ID",
                        }
                    ),
                    'startdate': DatePickerInput(
                    options={
                    "format": "YYYY-MM-DD"}
                    ),
                   'enddate': DatePickerInput(
                    options={
                    "format": "YYYY-MM-DD"}
                    )}

class AddCutbackReterminationForm(ModelForm):
    """Adds and edits a cutback or retermination at either end of a wire.

    Only the cut end's tag is entered: the wet end tag for a wet-end cutback,
    the dry end tag for a dry-end one (views.save_cutback fills in the other).
    """
    UNIT_CHOICES = [
        ('m', 'Meters'),
        ('ft', 'Feet'),
    ]
    FEET_TO_METERS = 0.3048

    wetendtag_units = forms.ChoiceField(
        choices=UNIT_CHOICES,
        label="Units",
        initial='m',
        widget=forms.Select(attrs={"class": "form-control", "style": "max-width: 150px;"})
    )
    dryendtag_units = forms.ChoiceField(
        choices=UNIT_CHOICES,
        label="Units",
        initial='m',
        widget=forms.Select(attrs={"class": "form-control", "style": "max-width: 150px;"})
    )

    def clean_date(self):
        date = self.cleaned_data.get("date")

        if not date:
            raise ValidationError("Please enter a valid date.")

        if date > timezone.now().date():
            raise ValidationError("Date cannot be in the future.")

        return date

    class Meta:
        model = CutbackRetermination
        fields = [
            'date',
            'wire',
            'end',
            'wetendtag',
            'dryendtag',
            'terminationtype',
            'resets_cast_count',
            'notes',
        ]
        labels = {
            'wetendtag': 'New wet end tag',
            'dryendtag': 'New dry end tag',
        }

        widgets = {
            "notes": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Notes",
                }
            ),
            'date': DatePickerInput(
                options={"format": "YYYY-MM-DD"},
                attrs={"class": "form-control", "style": "max-width: 100%;"}
            ),
            'end': forms.RadioSelect(attrs={'class': 'form-check-input'}),
            'resets_cast_count': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'wetendtag': forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter wet-end tag",
                    "step": "any",
                    "style": "max-width: 100%;",
                }
            ),
            'dryendtag': forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter dry-end tag",
                    "step": "any",
                    "style": "max-width: 100%;",
                }
            ),
            'wire': forms.Select(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 100%;",
                }
            ),
            'terminationtype': forms.Select(
                attrs={"class": "form-control", "style": "max-width: 100%;"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Customize wire dropdown labels
        self.fields['wire'].queryset = active_wires(self.instance)
        choices = []
        for wire in self.fields['wire'].queryset:
            if wire.active_winch:
                choice_label = f"{wire} - {wire.active_winch}"
            else:
                choice_label = f"{wire}"
            choices.append((wire.id, choice_label))
        self.fields['wire'].widget.choices = choices
        # A new cutback is dated today unless told otherwise.
        if not self.instance.pk and 'date' not in self.initial:
            self.initial['date'] = datetime.today().date()
        # Tags may be entered in feet and are stored in whole meters.
        for name in ('wetendtag', 'dryendtag'):
            self.fields[name] = forms.FloatField(
                required=False, label=self.fields[name].label,
                widget=self.fields[name].widget)

    def clean(self):
        cleaned_data = super().clean()
        end = cleaned_data.get('end') or CutbackRetermination.WET
        cut, other = ('wetendtag', 'dryendtag') if end == CutbackRetermination.WET else ('dryendtag', 'wetendtag')

        value = cleaned_data.get(cut)
        if value is None:
            self.add_error(cut, 'Enter the new tag for the end that was cut.')
        else:
            if cleaned_data.get(f'{cut}_units') == 'ft':
                value *= self.FEET_TO_METERS
            cleaned_data[cut] = round(value)

        # The other end's tag isn't entered here: keep what the record has
        # (views.save_cutback fills it in).
        cleaned_data[other] = getattr(self.instance, other)
        return cleaned_data


class TerminationTypeForm(ModelForm):
    class Meta:
        model = TerminationType
        fields = ['name']
        widgets = {'name': forms.TextInput(attrs={'class': 'form-control'})}


class EditCutbackReterminationForm(ModelForm):
  
    class Meta:
        model = CutbackRetermination
  
        fields = [
            'date',
            'wire',
            'wetendtag',
            'notes',
        ]

        widgets = {
            "notes": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 100%; align: center;",
                    "placeholder": "Notes",
                }
            ),
            'date': DatePickerInput(
                    options={
                    "format": "YYYY-MM-DD"})
            }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Customize wire dropdown labels
        self.fields['wire'].queryset = active_wires(self.instance)
        choices = []
        for wire in self.fields['wire'].queryset:
            if wire.active_winch:
                choice_label = f"{wire} - {wire.active_winch}"
            else:
                choice_label = f"{wire}"
            choices.append((wire.id, choice_label))
        self.fields['wire'].widget.choices = choices


class CruiseAddForm(ModelForm):

    class Meta:
        model = Cruise
        fields = [
            'number',
            'startdate',
            'enddate',
        ]

        widgets = {
                    "number": forms.TextInput(
                    attrs={
                    "class": "form-control",
                    "style": "max-width: 100%; align: center;",
                    "placeholder": "Cruise ID",
                        }
                    ),
                    'startdate': DatePickerInput(
                    options={
                    "format": "YYYY-MM-DD"}
                    ),
					'enddate': DatePickerInput(
                    options={
                    "format": "YYYY-MM-DD"}
                    )}

class AddOperatorForm(ModelForm):

    class Meta:
        model = WinchOperator
        fields = [
            'name',
            'status',
        ]

class CruiseReportForm(forms.Form):
    start_date = forms.DateField()
    end_date = forms.DateField()

    widgets = {'start_date': DateTimePickerInput(), 
            'end_date': DateTimePickerInput(),}
    
    def clean_start_date(self):
        start = self.cleaned_data['start_date']
        end = self.cleaned_data['end_date']

        if end < start:
            raise ValidationError(_('end date must be after start date'))

        return data
		
class WinchAddForm(ModelForm):

    class Meta:
        model = Winch
        fields = [
            'name',
            'status',
            'controller_id',
        ]

class BreaktestForm(ModelForm):
    """Adds and edits a break test, laid out like the cutback form."""

    def clean_date(self):
        date = self.cleaned_data.get("date")
        if not date:
            raise ValidationError("Please enter a valid date.")
        if date > timezone.now().date():
            raise ValidationError("Date cannot be in the future.")
        return date

    def clean_pdf_file(self):
        pdf = self.cleaned_data.get('pdf_file')
        # Only a newly chosen file needs checking (not one already saved).
        if pdf and hasattr(pdf, 'content_type') and not pdf.name.lower().endswith('.pdf'):
            raise ValidationError('Choose a PDF file.')
        return pdf

    class Meta:
        model = Breaktest
        fields = [
            'date',
            'wire',
            'testedbreakingload',
            'pdf_file',
            'notes',
        ]
        labels = {
            'pdf_file': 'Test report (PDF)',
        }
        widgets = {
            'date': DatePickerInput(
                options={"format": "YYYY-MM-DD"},
                attrs={"class": "form-control", "style": "max-width: 100%;"}
            ),
            'wire': forms.Select(attrs={"class": "form-control", "style": "max-width: 100%;"}),
            'testedbreakingload': forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            'pdf_file': forms.ClearableFileInput(attrs={"class": "form-control-file", "accept": ".pdf,application/pdf"}),
            'notes': forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Notes"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Customize wire dropdown labels
        self.fields['wire'].queryset = active_wires(self.instance)
        choices = []
        for wire in self.fields['wire'].queryset:
            if wire.active_winch:
                choice_label = f"{wire} - {wire.active_winch}"
            else:
                choice_label = f"{wire}"
            choices.append((wire.id, choice_label))
        self.fields['wire'].widget.choices = choices
        # A new break test is dated today unless told otherwise.
        if not self.instance.pk and 'date' not in self.initial:
            self.initial['date'] = datetime.today().date()


# The add and edit views used to have a form each; they were identical.
BreaktestAddForm = BreaktestEditForm = BreaktestForm

class LubricationForm(ModelForm):
    """Adds and edits a lubrication, laid out like the cutback form."""

    def clean_date(self):
        date = self.cleaned_data.get("date")
        if not date:
            raise ValidationError("Please enter a valid date.")
        if date > timezone.now().date():
            raise ValidationError("Date cannot be in the future.")
        return date

    class Meta:
        model = Lubrication
        fields = [
            'date',
            'wire',
            'lubetype',
            'lubestartmetermark',
            'lubeendmetermark',
            'lubelength',
            'notes',
        ]
        labels = {
            'lubestartmetermark': 'Start meter mark (m)',
            'lubeendmetermark': 'End meter mark (m)',
            'lubelength': 'Length lubed (m)',
        }
        help_texts = {
            'lubelength': 'Left blank, it is worked out from the meter marks.',
        }
        widgets = {
            'date': DatePickerInput(
                options={"format": "YYYY-MM-DD"},
                attrs={"class": "form-control", "style": "max-width: 100%;"}
            ),
            'wire': forms.Select(attrs={"class": "form-control", "style": "max-width: 100%;"}),
            'lubetype': forms.TextInput(attrs={"class": "form-control", "placeholder": "Lube type"}),
            'lubestartmetermark': forms.NumberInput(attrs={"class": "form-control"}),
            'lubeendmetermark': forms.NumberInput(attrs={"class": "form-control"}),
            'lubelength': forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            'notes': forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Notes"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Customize wire dropdown labels
        self.fields['wire'].queryset = active_wires(self.instance)
        choices = []
        for wire in self.fields['wire'].queryset:
            if wire.active_winch:
                choice_label = f"{wire} - {wire.active_winch}"
            else:
                choice_label = f"{wire}"
            choices.append((wire.id, choice_label))
        self.fields['wire'].widget.choices = choices
        # A new lubrication is dated today unless told otherwise.
        if not self.instance.pk and 'date' not in self.initial:
            self.initial['date'] = datetime.today().date()

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get('lubestartmetermark')
        end = cleaned_data.get('lubeendmetermark')
        if cleaned_data.get('lubelength') is None and start is not None and end is not None:
            cleaned_data['lubelength'] = abs(end - start)
        return cleaned_data


# The add and edit views used to have a form each; they were identical.
LubricationAddForm = LubricationEditForm = LubricationForm

class UnolsWireReportForm(ModelForm):

    class Meta:
        model = Cast
        fields = [
            'startdate',
            'enddate',
        ]

        widgets = {'startdate': DateTimePickerInput(), 
                   'enddate': DateTimePickerInput()}

class WinchOperatorTableForm(forms.ModelForm):
    status = forms.BooleanField(required=False, initial=True, label='Active',
                                help_text='Only active operators can be chosen for new casts.')

    class Meta:
        model = WinchOperator
        exclude = []

        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 450px; align: center;",
                    "placeholder": "Name as it should appear on casts and reports",
                }
            ),
        }

class CruiseTableForm(forms.ModelForm):
    class Meta:
        model = Cruise
        exclude = []

        widgets = {
            "number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 450px; align: center;",
                    "placeholder": "Cruise ID",
                }),
        }

class DeploymentTableForm(forms.ModelForm):
    status = forms.BooleanField(required=False, initial=True, label='Active',
                                help_text='Only active deployment types can be chosen for new casts.')

    class Meta:
        model = DeploymentType
        exclude = []

        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 450px; align: center;",
                    "placeholder": "name",
                }),
            "equipment": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 450px; align: center;",
                    "placeholder": "equipment details",
                }),
            "notes": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 450px; align: center;",
                    "placeholder": "notes",
                }),
        }

class WinchTableForm(forms.ModelForm):
    status = forms.BooleanField(required=False, initial=True, label='Active',
                                help_text='Only active winches can be chosen for new casts and wire assignments.')

    class Meta:
        model = Winch
        fields = ['name', 'status', 'manufacturer', 'model', 'serial_number', 'controller_id']

        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 450px; align: center;",
                    "placeholder": "name",
                }),
            "manufacturer": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 450px; align: center;",
                    "placeholder": "manufacturer",
                }),
            "model": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 450px; align: center;",
                    "placeholder": "model",
                }),
            "serial_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 450px; align: center;",
                    "placeholder": "serial number",
                }),
            "controller_id": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 150px;",
                    "min": "0",
                }),
        }

class WireAddForm(ModelForm):
    """Add tension member (inventories/wireadd.html). The dry and wet end
    tags are entered in the same units, and stored in whole meters."""
    UNIT_CHOICES = [
        ('m', 'Meters'),
        ('ft', 'Feet'),
    ]
    FEET_TO_METERS = 0.3048

    # Not the model's whole-number field: a tag in feet converts to meters.
    dryendtag = forms.FloatField(
        label="Dry end tag",
        min_value=0,
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": "Dry end tag", "step": "any"})
    )

    wetendtag = forms.FloatField(
        label="Wet end tag",
        min_value=0,
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": "Wet end tag", "step": "any"})
    )

    tag_units = forms.ChoiceField(
        choices=UNIT_CHOICES,
        label="Units",
        initial='m',
        widget=forms.Select(attrs={"class": "form-control"})
    )

    initial_testedbreakingload = forms.IntegerField(
        label="Initial tested breaking load (lbf)",
        required=False,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "placeholder": "Enter tested breaking load",
            "step": "1",
            "style": "max-width: 100%;",
        })
    )

    factorofsafety = forms.ModelChoiceField(
        queryset=FactorOfSafety.objects.filter(factorofsafety__gte=MIN_FACTOR_OF_SAFETY),
        empty_label="Select a factor of safety",
        label="Factor of safety",
        widget=forms.Select(attrs={"class": "form-control", "style": "max-width: 100%;"}),
        to_field_name="factorofsafety"  # This tells Django which field to display in options
    )

    location = forms.ModelChoiceField(
        queryset=Location.objects.all().order_by('location'),
        empty_label="Select initial location",
        label="Initial location",
        required=True,
        widget=forms.Select(attrs={"class": "form-control"})
    )

    # A choice must be made: a winch, or none, which means a storage drum.
    # (A plain winch dropdown can't be required and still mean "none".)
    STORAGE_DRUM = 'storage'
    winch = forms.ChoiceField(
        label="Initial winch assignment",
        widget=forms.Select(attrs={"class": "form-control"})
    )

    class Meta:
        model = Wire
        fields = [
            'nsfid',
            'manufacturerid',
            'wirerope',
            'dateacquired',
            'status',
            'factorofsafety',
            'dryendtag',
            'notes',
        ]

        widgets = {
            'dateacquired': DatePickerInput(
                options={"format": "YYYY-MM-DD"},
                attrs={"class": "form-control", "style": "max-width: 100%;"}
            ),
            "nsfid": forms.TextInput(
                attrs={"class": "form-control", "style": "max-width: 100%;", "placeholder": "Tension member ID"}
            ),
            "manufacturerid": forms.TextInput(
                attrs={"class": "form-control", "style": "max-width: 100%;", "placeholder": "Manufacturer serial number"}
            ),
            "wirerope": forms.Select(
                attrs={"class": "form-control", "style": "max-width: 100%;"}
            ),
            "notes": forms.Textarea(
                attrs={"class": "form-control", "rows": 3, "placeholder": "Notes"}
            ),
            "status": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # A new tension member is acquired today unless told otherwise.
        self.initial.setdefault('dateacquired', datetime.today().date())
        self.fields['winch'].choices = (
            [('', 'Select a winch'), (self.STORAGE_DRUM, 'None (on a storage drum)')]
            + [(winch.pk, str(winch)) for winch in Winch.objects.filter(status=True)])
        # Every field but the notes must be filled in.
        for name in ('nsfid', 'dateacquired', 'wirerope', 'manufacturerid',
                     'initial_testedbreakingload', 'factorofsafety'):
            self.fields[name].required = True

    def clean_winch(self):
        value = self.cleaned_data['winch']
        if value == self.STORAGE_DRUM:
            return None
        return Winch.objects.get(pk=value)

    def clean(self):
        cleaned_data = super().clean()

        # Both tags are in the chosen units; store whole meters.
        to_meters = self.FEET_TO_METERS if cleaned_data.get('tag_units') == 'ft' else 1
        for name in ('dryendtag', 'wetendtag'):
            if cleaned_data.get(name) is not None:
                cleaned_data[name] = round(cleaned_data[name] * to_meters)

        return cleaned_data

class WireEditForm(WireAddForm):
    """Edit a tension member's details: the add form's fields and rules
    (inventories/wire_fields.html), less what is recorded elsewhere and
    shown read-only: where it is (wire moves), the wet end tag (cutbacks)
    and the tested breaking load (break tests). Units apply to the dry
    end tag."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('location', 'winch', 'wetendtag', 'initial_testedbreakingload'):
            del self.fields[name]
        # The choices are keyed by factor value (to_field_name), but a bound
        # instance supplies its FactorOfSafety id, which matches no choice, so
        # the wire's current factor of safety was never preselected.
        if self.instance.pk and self.instance.factorofsafety_id:
            self.initial['factorofsafety'] = self.instance.factorofsafety.factorofsafety


class WireRopeDataForm(ModelForm):
    """Adds and edits a wire type."""

    class Meta:
        model = WireRopeData
        fields = [
            'name',
            'diameter',
            'construction',
            'cabletype',
            'manufacturer',
            'manufacturerpartnumber',
            'nominalbreakingload',
            'weightperfoot',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g. 322 EM'}),
            'diameter': forms.NumberInput(attrs={'step': '0.001', 'min': '0', 'placeholder': 'inches'}),
            'construction': forms.TextInput(attrs={'placeholder': 'e.g. 3x19'}),
            'manufacturer': forms.TextInput(),
            'manufacturerpartnumber': forms.TextInput(),
        }


# The add and edit views used to have a form each; they were identical.
WireRopeDataEditForm = WireRopeDataAddForm = WireRopeDataForm

class CastFilterForm(forms.Form):
    winch = forms.ModelChoiceField(queryset=Winch.objects.all(), empty_label='All winches', required=False)
    deploymenttype = forms.ModelChoiceField(queryset=DeploymentType.objects.all(), empty_label='All deployments', required=False)
    operator = forms.ModelChoiceField(queryset=WinchOperator.objects.all(), empty_label='All operators', required=False)
    wire = forms.ModelChoiceField(queryset=Wire.objects.all(), empty_label='All wires', required=False)
    startdate = forms.DateTimeField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    enddate = forms.DateTimeField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Customize wire dropdown labels
        self.fields['wire'].queryset = Wire.objects.all()
        choices = []
        for wire in self.fields['wire'].queryset:
            if wire.active_winch:
                choice_label = f"{wire} - {wire.active_winch}"
            else:
                choice_label = f"{wire}"
            choices.append((wire.id, choice_label))
        self.fields['wire'].widget.choices = choices

class PlaceSelect(forms.Select):
    """A tension member dropdown whose options carry where each one is now
    (data-place), for the move form's "Currently" line (static/js/current-place.js)."""
    places = {}     # wire id -> its latest move

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        move = self.places.get(getattr(value, 'value', value))
        if move:
            option['attrs']['data-place'] = move.place
            if move.location_id:
                # Becomes the form's location: a winch-only move keeps it.
                option['attrs']['data-location'] = move.location_id
        return option


class WireLocationForm(ModelForm):
    """A wire move (inventories/wirelocation_fields.html): the tension
    member goes onto a winch, or onto no winch, which means a storage
    drum. Who entered it is set by the view."""

    class Meta:
        model = WireLocation
        fields = ['date', 'wireid', 'winch', 'location', 'notes']
        labels = {'wireid': 'Tension member'}
        widgets = {
            'date': DatePickerInput(options={"format": "YYYY-MM-DD"}),
            'wireid': forms.Select(attrs={'class': 'form-control'}),
            'winch': forms.Select(attrs={'class': 'form-control'}),
            'location': forms.Select(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Notes'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Active winches only, plus this move's own when editing.
        choices = Q(status=True)
        if self.instance.winch_id is not None:
            choices |= Q(pk=self.instance.winch_id)
        self.fields['winch'].queryset = Winch.objects.filter(choices)
        self.fields['winch'].empty_label = 'None (on a storage drum)'
        self.fields['wireid'].queryset = active_wires(self.instance, 'wireid')
        if self.instance.pk:
            # Editing: where this move took it from.
            previous = WireLocation.with_previous([self.instance])[0].previous
            self.moved_from = previous.place if previous else 'Nowhere (its first move)'
        else:
            # Adding: where each tension member is now.
            places = {}
            for move in WireLocation.objects.select_related('winch', 'location').order_by('date', 'id'):
                places[move.wireid_id] = move
            widget = PlaceSelect(attrs={'class': 'form-control', 'data-shows-place': 'current-place'})
            widget.places = places
            widget.choices = self.fields['wireid'].widget.choices
            self.fields['wireid'].widget = widget
            wire = self.initial.get('wireid')
            latest = places.get(int(wire)) if str(wire or '').isdigit() else None
            self.current_place = latest.place if latest else None
            if latest and latest.location_id:
                self.initial.setdefault('location', latest.location_id)
        # Every move says where the tension member ends up: winch (or a
        # storage drum) and location.
        self.fields['location'].required = True
        self.fields['location'].help_text = 'Where it is after this move. Starts at its current location.'
        if not self.instance.pk and not self.initial.get('date'):
            self.initial['date'] = datetime.today().date()


class LocationForm(ModelForm):

    class Meta:
        model = Location
        fields = [
            'location',
        ]
     
        widgets = {
            "location": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 100%; align: center;",
                    "placeholder": "location",
                }),
        }

class DataFilterForm(forms.Form):
    start_date = forms.DateTimeField(
        input_formats=['%Y-%m-%d %H:%M:%S'],  # Adjust as necessary
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'})
    )
    end_date = forms.DateTimeField(
        input_formats=['%Y-%m-%d %H:%M:%S'],  # Adjust as necessary
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'})
    )
    winch = forms.ModelChoiceField(queryset=Winch.objects.all())

class CalibrationWorksheetForm(ModelForm):
    """A calibration's details (step 1 of adding one, and Edit details),
    laid out like the cutback form."""

    def clean_date(self):
        date = self.cleaned_data.get("date")
        if not date:
            raise ValidationError("Please enter a valid date.")
        if date > timezone.now().date():
            raise ValidationError("Date cannot be in the future.")
        return date

    class Meta:
        model = Calibration
        fields = ['date', 'wire', 'operator', 'weightofgear', 'notes']
        labels = {
            'date': 'Date',
            'weightofgear': 'Weight of gear (lb)',
        }
        widgets = {
            'date': DatePickerInput(
                options={"format": "YYYY-MM-DD"},
                attrs={"class": "form-control", "style": "max-width: 100%;"}
            ),
            'wire': forms.Select(attrs={"class": "form-control", "style": "max-width: 100%;"}),
            'operator': forms.TextInput(attrs={"class": "form-control", "placeholder": "Name"}),
            'weightofgear': forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            'notes': forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Notes"}),
        }



    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Customize wire dropdown labels
        self.fields['wire'].queryset = active_wires(self.instance)
        choices = []
        for wire in self.fields['wire'].queryset:
            if wire.active_winch:
                choice_label = f"{wire} - {wire.active_winch}"
            else:
                choice_label = f"{wire}"
            choices.append((wire.id, choice_label))
        self.fields['wire'].widget.choices = choices


        # Set required fields
        self.fields['date'].required = True
        self.fields['operator'].required = True
        self.fields['wire'].required = True
        # A new calibration is dated today unless told otherwise.
        if not self.instance.pk and 'date' not in self.initial:
            self.initial['date'] = datetime.today().date()

        self.fields['wire'].label_from_instance = lambda obj: (
            f"{obj} - {obj.active_winch}" if getattr(obj, 'active_winch', None) else f"{obj}"
        )
# One reading of a calibration: the load applied, what the load cell read,
# and its raw output. The three kinds of reading share the fields.
READING_WIDGETS = {
    'appliedload': forms.NumberInput(attrs={'class': 'appliedload form-control form-control-sm', 'min': '0'}),
    'loadcelltension': forms.NumberInput(attrs={'class': 'loadcelltension form-control form-control-sm'}),
    'loadcellrawmv': forms.NumberInput(attrs={'class': 'loadcellrawmv form-control form-control-sm', 'step': 'any'}),
}
READING_FIELDS = ['appliedload', 'loadcelltension', 'loadcellrawmv']


class TensionVerificationForm(forms.ModelForm):
    class Meta:
        model = TensionVerification
        fields = READING_FIELDS
        widgets = READING_WIDGETS


class TensionCalibrationForm(forms.ModelForm):
    class Meta:
        model = TensionCalibration
        fields = READING_FIELDS
        widgets = READING_WIDGETS


class CalibrationVerificationForm(forms.ModelForm):
    class Meta:
        model = CalibrationVerification
        fields = READING_FIELDS
        widgets = READING_WIDGETS


# can_delete: a saved reading can be removed in the readings editor.
TensionVerificationFormSet = modelformset_factory(
    TensionVerification, form=TensionVerificationForm, extra=2, can_delete=True)
TensionCalibrationFormSet = modelformset_factory(
    TensionCalibration, form=TensionCalibrationForm, extra=2, can_delete=True)
CalibrationVerificationFormSet = modelformset_factory(
    CalibrationVerification, form=CalibrationVerificationForm, extra=3, can_delete=True)


class UDPStreamForm(ModelForm):
    class Meta:
        model = UDPStream
        fields = [
            'winch',
            'listen_address',
            'port',
            'enabled',
        ]

    def clean_port(self):
        port = self.cleaned_data.get('port')
        if port is not None and not 1 <= port <= 65535:
            raise ValidationError('A UDP port must be between 1 and 65535.')
        return port

    def clean(self):
        cleaned_data = super().clean()

        listen_address = cleaned_data.get('listen_address')
        port = cleaned_data.get('port')
        enabled = cleaned_data.get('enabled')

        # Only enabled streams need to have unique address/port combinations.
        if enabled and listen_address and port:
            conflicting_streams = UDPStream.objects.filter(
                enabled=True,
                listen_address=listen_address,
                port=port,
            )

            # Exclude this stream when editing an existing record.
            if self.instance.pk:
                conflicting_streams = conflicting_streams.exclude(
                    pk=self.instance.pk
                )

            if conflicting_streams.exists():
                raise ValidationError(
                    'An enabled UDP stream already uses this listen '
                    'address and port combination. Choose a different '
                    'address or port, or disable the other stream.'
                )

        return cleaned_data

class WinchLoggingForm(forms.ModelForm):

    class Meta:
        model = Winch
        fields = [
            'logging_tension_threshold',
            'logging_speed_threshold',
            'logging_inactive_mode',
            'logging_interval_minutes',
            'logging_binning_enabled',
            'logging_bin_seconds',
        ]

        widgets = {
            'logging_tension_threshold': forms.NumberInput(
                attrs={'class': 'form-control', 'min': '0', 'step': 'any'}
            ),
            'logging_speed_threshold': forms.NumberInput(
                attrs={'class': 'form-control', 'min': '0', 'step': 'any'}
            ),
            'logging_inactive_mode': forms.Select(
                attrs={'class': 'form-control'}
            ),
            'logging_interval_minutes': forms.NumberInput(
                attrs={'class': 'form-control', 'min': '1'}
            ),
            'logging_binning_enabled': forms.CheckboxInput(
                attrs={'class': 'form-check-input'}
            ),
            'logging_bin_seconds': forms.NumberInput(
                attrs={'class': 'form-control', 'min': '1'}
            ),
        }

    def clean(self):
        cleaned_data = super().clean()

        interval = cleaned_data.get('logging_interval_minutes')
        bin_seconds = cleaned_data.get('logging_bin_seconds')

        if interval is not None and interval < 1:
            self.add_error(
                'logging_interval_minutes',
                'The logging interval must be at least 1 minute.'
            )

        if bin_seconds is not None and bin_seconds < 1:
            self.add_error(
                'logging_bin_seconds',
                'The bin duration must be at least 1 second.'
            )

        return cleaned_data


class SiteSettingsForm(forms.ModelForm):

    class Meta:
        model = SiteSettings
        fields = ['vessel_name', 'institution']
        widgets = {
            'vessel_name': forms.TextInput(attrs={'class': 'form-control', 'style': 'max-width: 450px'}),
            'institution': forms.TextInput(attrs={'class': 'form-control', 'style': 'max-width: 450px'}),
        }
