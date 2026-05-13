from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import APPLIANCE_TYPES, ROLE_CHOICES, Appliance, PricingPlan, ServiceRequest


class UserRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=ROLE_CHOICES, initial="homeowner")

    class Meta:
        model = User
        fields = ["username", "email", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data.get("email")
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("A user with that email already exists.")
        return email


class ApplianceForm(forms.ModelForm):
    # Appliance form for homeowners to add/edit appliances
    class Meta:
        model = Appliance
        fields = ["name", "appliance_type", "power_rating"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g., Living Room Light"}),
            "appliance_type": forms.Select(attrs={"class": "form-control"}),
            "power_rating": forms.NumberInput(attrs={"class": "form-control", "step": 0.1, "min": 0.1}),
        }


class PricingPlanForm(forms.ModelForm):
    # Pricing plan form for admins
    class Meta:
        model = PricingPlan
        fields = ["name", "pricing_type", "base_rate", "peak_rate", "renewable_discount"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "pricing_type": forms.Select(attrs={"class": "form-control"}),
            "base_rate": forms.NumberInput(attrs={"class": "form-control", "step": 0.01, "min": 0.01}),
            "peak_rate": forms.NumberInput(attrs={"class": "form-control", "step": 0.01, "min": 0.01}),
            "renewable_discount": forms.NumberInput(attrs={"class": "form-control", "step": 0.01, "min": 0}),
        }


class ServiceRequestForm(forms.ModelForm):
    # Service request form for homeowners
    class Meta:
        model = ServiceRequest
        fields = ["appliance", "description"]
        widgets = {
            "appliance": forms.Select(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "Describe the issue..."}),
        }

    def __init__(self, *args, **kwargs):
        homeowner = kwargs.pop('homeowner', None)
        super().__init__(*args, **kwargs)
        if homeowner:
            self.fields['appliance'].queryset = Appliance.objects.filter(homeowner=homeowner)

