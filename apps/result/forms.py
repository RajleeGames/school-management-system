# apps/result/forms.py
from django import forms
from django.forms import modelformset_factory

from apps.corecode.models import AcademicSession, AcademicTerm, Subject
from .models import Result


class CreateResults(forms.Form):
    session = forms.ModelChoiceField(queryset=AcademicSession.objects.all(), required=True)
    term = forms.ModelChoiceField(queryset=AcademicTerm.objects.all(), required=True)
    subjects = forms.ModelMultipleChoiceField(
        queryset=Subject.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        required=True,
    )


class ResultEditForm(forms.ModelForm):
    class Meta:
        model = Result
        # IMPORTANT: include 'id' so formset renders form-<i>-id hidden input
        fields = ("id", "test_score", "exam_score")
        widgets = {
            "id": forms.HiddenInput(),
            "test_score": forms.NumberInput(
                attrs={
                    "class": "form-control form-control-sm test-input",
                    "min": "0",
                    "max": "100",
                    "step": "1",
                }
            ),
            "exam_score": forms.NumberInput(
                attrs={
                    "class": "form-control form-control-sm exam-input",
                    "min": "0",
                    "max": "100",
                    "step": "1",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        """
        Make numeric fields optional so untouched rows won't raise 'required' errors.
        """
        super().__init__(*args, **kwargs)
        # Make these not required so blank inputs are accepted
        self.fields["test_score"].required = False
        self.fields["exam_score"].required = False

    def clean_test_score(self):
        """
        If user left the input blank, preserve the original value (don't force 0).
        Otherwise validate numeric range.
        """
        val = self.cleaned_data.get("test_score")
        # None means blank input — preserve initial value if present
        if val is None:
            # if initial exists, use it; otherwise return None (view/model will handle)
            return self.initial.get("test_score", None)
        if val < 0 or val > 100:
            raise forms.ValidationError("Test score must be between 0 and 100.")
        return val

    def clean_exam_score(self):
        """
        Same behavior as clean_test_score.
        """
        val = self.cleaned_data.get("exam_score")
        if val is None:
            return self.initial.get("exam_score", None)
        if val < 0 or val > 100:
            raise forms.ValidationError("Exam score must be between 0 and 100.")
        return val

    def has_changed(self):
        """
        Custom has_changed: ignore empty-string inputs (treat them as 'no change').
        This prevents blank fields from being treated as changes and thus saved.
        """
        # follow BaseForm.has_changed() contract but adapt to ignore blanks
        if not self.is_bound:
            return False

        changed = []
        for name, field in self.fields.items():
            # Hidden 'id' we don't consider a change trigger
            if name == "id":
                continue

            prefixed_name = self.add_prefix(name)
            # If the field wasn't submitted at all, skip it
            if prefixed_name not in self.data:
                continue

            raw_value = self.data.get(prefixed_name)

            # Treat empty string as "no change"
            if raw_value == "" or raw_value is None:
                continue

            initial = self.initial.get(name, "")
            # Compare stringified values (works for simple numeric/text)
            if str(initial) != str(raw_value):
                changed.append(name)

        # store _changed_data similar to BaseForm so code that reads it still works
        self._changed_data = changed
        return bool(changed)


# The formset used by the view
EditResults = modelformset_factory(
    Result,
    form=ResultEditForm,
    extra=0,
    can_delete=True,
)
