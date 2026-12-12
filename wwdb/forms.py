from django import forms
from django.forms import ModelForm
from .models import *
from bootstrap_datepicker_plus.widgets import DatePickerInput, DateTimePickerInput
from django.forms.widgets import HiddenInput
from datetime import datetime
from django.core.exceptions import ValidationError
from django.forms import modelformset_factory
from django.utils import timezone


class StartCastForm(ModelForm):
    flagforreview = forms.BooleanField(required=False)
    deploymenttype = forms.ModelChoiceField(DeploymentType.objects.filter(status=True), widget=forms.Select(attrs={'class': 'form-control'}))
    winch = forms.ModelChoiceField(Winch.objects.filter(status=True), widget=forms.Select(attrs={'class': 'form-control'}))
    startoperator = forms.ModelChoiceField(WinchOperator.objects.filter(status=True), widget=forms.Select(attrs={'class': 'form-control'}))


    class Meta:
        model = Cast
        fields = [
            'startoperator',
            'startdate',
            'deploymenttype',
            'winch',
            'notes',
            'flagforreview',
        ]

        widgets = {
            'startdate': DateTimePickerInput(),
            "notes": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 100%; align: center;",
                    "placeholder": "Notes",
                }),
            }


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        active_operators = WinchOperator.objects.filter(status=True)
        active_winches = Winch.objects.filter(status=True)
        active_deployments = DeploymentType.objects.filter(status=True)
        self.fields['startoperator'].queryset  = active_operators
        self.fields['winch'].queryset  = active_winches
        self.fields['deploymenttype'].queryset  = active_deployments


class ManualCastForm(ModelForm):

    class Meta:
        model = Cast
        fields = [
            'startoperator',
            'endoperator',
            'startdate',
            'enddate',
            'deploymenttype',
            'winch',
            'wire',
            'notes',
            'maxtension',
            'maxpayout',
        ]

        widgets = {
            "notes": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 100%; align: center;",
                    "placeholder": "Notes",
                }
            ),
            'startdate': DateTimePickerInput(), 
            'enddate': DateTimePickerInput()
            }

class StartEndCastForm(ModelForm):
    flagforreview = forms.BooleanField(required=False)
    wirerinse = forms.BooleanField(required=False)
    deploymenttype = forms.ModelChoiceField(DeploymentType.objects.filter(status=True), widget=forms.Select(attrs={'class': 'form-control'}))
    winch = forms.ModelChoiceField(Winch.objects.filter(status=True), widget=forms.Select(attrs={'class': 'form-control'}))
    startoperator = forms.ModelChoiceField(WinchOperator.objects.filter(status=True), widget=forms.Select(attrs={'class': 'form-control'}))
    endoperator = forms.ModelChoiceField(WinchOperator.objects.filter(status=True), widget=forms.Select(attrs={'class': 'form-control'}))

    class Meta:
        model = Cast
        fields = [
            'startoperator',
            'endoperator',
            'startdate',
            'enddate',
            'deploymenttype',
            'winch',
            'wire',
            'notes',
            'maxtension',
            'maxpayout',
        ]

        widgets = {
            "notes": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 100%; align: center;",
                    "placeholder": "Notes",
                }
            ),
            'startdate': DateTimePickerInput(), 
            'enddate': DateTimePickerInput()
            }

class EndCastForm(ModelForm):
    flagforreview = forms.BooleanField(required=False)
    wirerinse = forms.BooleanField(required=False)
    endoperator = forms.ModelChoiceField(WinchOperator.objects.filter(status=True), widget=forms.Select(attrs={'class': 'form-control'}))

  
    class Meta:
        model = Cast
  
        fields = [
            'endoperator',
            'notes',
            'enddate',
            'wirerinse',
            'flagforreview',
        ]

        widgets = {
            'enddate': DateTimePickerInput(),
            "notes": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 100%; align: center;",
                    "placeholder": "Notes",
                }),
            }

"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        active_operators = WinchOperator.objects.filter(status=True)
        self.fields['endoperator'].queryset  = active_operators
"""

"""       
    def is_valid(self):
        valid = super().is_valid()

        if hasattr(self, 'cleaned_data') and valid:

            start_date = self.cleaned_data.get('startdate')
            end_date = self.cleaned_data.get('enddate')
            if not end_date:
                self.add_error('enddate', 'Please enter end date')
                valid = False
            elif end_date < start_date:
                self.add_error('enddate', 'End date must be greater than start date')
                valid = False
        return valid     
""" 

class EditCastForm(ModelForm):
    flagforreview = forms.BooleanField(required=False)
  
    class Meta:
        model = Cast
  
        fields = [
            'startoperator',
            'endoperator',
            'startdate',
            'enddate',
            'deploymenttype',
            'winch',
            'notes',
            'flagforreview',
        ]

        widgets = {
            "notes": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 100%; align: center;",
                    "placeholder": "Notes",
                }
            ),
            'startdate': DateTimePickerInput(), 
            'enddate': DateTimePickerInput()
            }

        def is_valid(self):
            valid = super().is_valid()

            if hasattr(self, 'cleaned_data') and valid:

                start_date = self.cleaned_data.get('startdate')
                end_date = self.cleaned_data.get('enddate')
                if not end_date:
                    self.add_error('enddate', 'Please enter end date')
                    valid = False
                elif end_date < start_date:
                    self.add_error('enddate', 'End date must be greater than start date')
                    valid = False
            return valid  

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
        self.fields['wire'].queryset = Wire.objects.all()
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
        self.fields['wire'].queryset = Wire.objects.all()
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
        self.fields['wire'].queryset = Wire.objects.all()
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
        self.fields['wire'].queryset = Wire.objects.all()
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

class WireEditForm(ModelForm):
    UNIT_CHOICES = [
        ('m', 'Meters'),
        ('ft', 'Feet'),
    ]

    dryendtag_units = forms.ChoiceField(
        choices=UNIT_CHOICES,
        label="Units",
        initial='m',
        widget=forms.Select(
            attrs={"class": "form-control", "style": "max-width: 150px;"}
        )
    )

    factorofsafety = forms.ModelChoiceField(
        queryset=FactorOfSafety.objects.filter(factorofsafety__gte=MIN_FACTOR_OF_SAFETY),
        empty_label="Select Factor of Safety",
        label="Factor of Safety",
        widget=forms.Select(
            attrs={"class": "form-control", "style": "max-width: 100%;"}
        ),
        to_field_name="factorofsafety"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The choices are keyed by factor value (to_field_name), but a bound
        # instance supplies its FactorOfSafety id, which matches no choice, so
        # the wire's current factor of safety was never preselected.
        if self.instance.pk and self.instance.factorofsafety_id:
            self.initial['factorofsafety'] = self.instance.factorofsafety.factorofsafety

    class Meta:
        model = Wire
        fields = [
            'nsfid',
            'wirerope',
            'dateacquired',
            'status',
            'ownershipstatus',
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
            "wirerope": forms.Select(
                attrs={"class": "form-control", "style": "max-width: 100%;"}
            ),
            "notes": forms.TextInput(
                attrs={"class": "form-control", "style": "max-width: 100%;", "placeholder": "Notes"}
            ),
            "dryendtag": forms.NumberInput(
                attrs={"class": "form-control", "placeholder": "Enter dry end tag", "step": "any", "style": "max-width: 100%;"}
            ),
            "status": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "ownershipstatus": forms.Select(
                attrs={"class": "form-control", "style": "max-width: 100%;"}
            ),
        }

    def clean(self):
        cleaned_data = super().clean()
        dryendtag = cleaned_data.get('dryendtag')
        unit = cleaned_data.get('dryendtag_units')

        if dryendtag is not None and unit == 'ft':
            cleaned_data['dryendtag'] = round(dryendtag * 0.3048, 3)

        return cleaned_data


class WireAddForm(ModelForm):
    UNIT_CHOICES = [
        ('m', 'Meters'),
        ('ft', 'Feet'),
    ]

    dryendtag_units = forms.ChoiceField(
        choices=UNIT_CHOICES,
        label="Units",
        initial='m',
        widget=forms.Select(attrs={"class": "form-control", "style": "max-width: 150px;"})
    )

    wetendtag = forms.DecimalField(
        label="Initial Wet End Tag (m)",
        required=True,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "placeholder": "Enter initial wet end tag",
            "step": "any",
            "style": "max-width: 100%;",
        })
    )

    wetendtag_units = forms.ChoiceField(
        choices=UNIT_CHOICES,
        label="Units",
        initial='m',
        widget=forms.Select(attrs={
            "class": "form-control",
            "style": "max-width: 150px;",
        })
    )

    initial_testedbreakingload = forms.IntegerField(
        label="Initial Tested Breaking Load",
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
        empty_label="Select Factor of Safety",
        label="Factor of Safety",
        widget=forms.Select(attrs={"class": "form-control", "style": "max-width: 100%;"}),
        to_field_name="factorofsafety"  # This tells Django which field to display in options
    )

    location = forms.ModelChoiceField(
        queryset=Location.objects.all().order_by('location'),
        empty_label="Select initial location",
        label="Initial Location",
        required=True,
        widget=forms.Select(attrs={"class": "form-control"})
    )

    winch = forms.ModelChoiceField(
        queryset=Winch.objects.filter(status=True),
        empty_label="Not assigned to a winch",
        label="Initial Winch Assignment",
        required=False,
        widget=forms.Select(attrs={"class": "form-control"})
    )

    class Meta:
        model = Wire
        fields = [
            'nsfid',
            'wirerope',
            'dateacquired',
            'status',
            'ownershipstatus',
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
            "wirerope": forms.Select(
                attrs={"class": "form-control", "style": "max-width: 100%;"}
            ),
            "notes": forms.TextInput(
                attrs={"class": "form-control", "style": "max-width: 100%;", "placeholder": "Notes"}
            ),
            "dryendtag": forms.NumberInput(
                attrs={"class": "form-control", "placeholder": "Enter dry end tag", "step": "any", "style": "max-width: 100%;"}
            ),
            "status": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "ownershipstatus": forms.Select(
                attrs={"class": "form-control", "style": "max-width: 100%;"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # wireadd() works out the wire's length from the wet and dry end
        # tags, so an empty dry end tag crashed the save with a server error.
        self.fields['dryendtag'].required = True

    def clean(self):
        cleaned_data = super().clean()

        # Convert dry end tag to meters if entered in feet
        dryendtag = cleaned_data.get('dryendtag')
        dry_unit = cleaned_data.get('dryendtag_units')

        if dryendtag is not None and dry_unit == 'ft':
            cleaned_data['dryendtag'] = round(dryendtag * 0.3048)

        # Convert wet end tag to meters if entered in feet
        wetendtag = cleaned_data.get('wetendtag')
        wet_unit = cleaned_data.get('wetendtag_units')

        if wetendtag is not None and wet_unit == 'ft':
            cleaned_data['wetendtag'] = round(wetendtag * 0.3048)

        return cleaned_data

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

class WireLocationForm(ModelForm):

    class Meta:
        model = WireLocation
        fields = [
            'date',
            'wireid',
            'winch',
            'location',
            'enteredby',
            'notes',
        ]

        widgets = {
            'date': DatePickerInput(
                    options={
                    "format": "YYYY-MM-DD"}
                    ),
            "notes": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "style": "max-width: 100%; align: center;",
                    "placeholder": "notes",
                }),
        }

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
        self.fields['wire'].queryset = Wire.objects.all()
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
class TensionVerificationForm(forms.ModelForm):
    class Meta:
        model = TensionVerification
        fields = ['appliedload', 'loadcelltension', 'loadcellrawmv']
        widgets = {
            'appliedload': forms.NumberInput(attrs={'class': 'appliedload form-control'}),
            'loadcelltension': forms.NumberInput(attrs={'class': 'loadcelltension form-control'}),
            'loadcellrawmv': forms.NumberInput(attrs={'class': 'loadcellrawmv form-control'}),
        }

class TensionCalibrationForm(forms.ModelForm):
    class Meta:
        model = TensionCalibration
        fields = ['appliedload', 'loadcelltension', 'loadcellrawmv']
        widgets = {
            'appliedload': forms.NumberInput(attrs={'class': 'appliedload form-control'}),
            'loadcelltension': forms.NumberInput(attrs={'class': 'loadcelltension form-control'}),
            'loadcellrawmv': forms.NumberInput(attrs={'class': 'loadcellrawmv form-control'}),
        }

class CalibrationVerificationForm(forms.ModelForm):
    class Meta:
        model = CalibrationVerification
        fields = ['appliedload', 'loadcelltension', 'loadcellrawmv']
        widgets = {
            'appliedload': forms.NumberInput(attrs={'class': 'appliedload form-control'}),
            'loadcelltension': forms.NumberInput(attrs={'class': 'loadcelltension form-control'}),
            'loadcellrawmv': forms.NumberInput(attrs={'class': 'loadcellrawmv form-control'}),
        }

TensionVerificationFormSet = modelformset_factory(
    TensionVerification,
    form=TensionVerificationForm,
    extra=2,
    can_delete=False
)

TensionCalibrationFormSet = modelformset_factory(
    TensionCalibration,
    form=TensionCalibrationForm,
    extra=2,
    can_delete=False
)

CalibrationVerificationFormSet = modelformset_factory(
    CalibrationVerification,
    form=CalibrationVerificationForm,
    extra=3,
    can_delete=False
)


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
