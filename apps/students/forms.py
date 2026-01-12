# apps/students/forms.py
from django import forms
from .models import Student

class StudentCreateForm(forms.ModelForm):
    # Guardian / parent fields (optional)
    guardian_first_name = forms.CharField(required=False, max_length=150, label="Guardian First name")
    guardian_last_name = forms.CharField(required=False, max_length=150, label="Guardian Last name")
    guardian_email = forms.EmailField(required=False, label="Guardian Email")
    guardian_phone = forms.CharField(required=False, max_length=30, label="Guardian Phone")
    guardian_address = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows":2}), label="Guardian Address")

    class Meta:
        model = Student
        fields = [
            "registration_number",
            "surname",
            "firstname",
            "other_name",
            "gender",
            "date_of_birth",
            "current_class",
            "date_of_admission",
            "parent_mobile_number",
            "address",
            "others",
        ]
