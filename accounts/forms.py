from django import forms
from django.contrib.auth import get_user_model

class SignupForm(forms.Form):
    first_name = forms.CharField(max_length=50, required=True)
    last_name = forms.CharField(max_length=50, required=True)
    username = forms.CharField(max_length=50, required=True)
    email = forms.EmailField(required=True)
    password = forms.CharField(widget=forms.PasswordInput, required=True)
    confirm_password = forms.CharField(widget=forms.PasswordInput, required=True)
    phone_number = forms.CharField(max_length=20, required=False)

    def clean_email(self):
        email = self.cleaned_data.get('email').lower()
        if get_user_model().objects.filter(email=email).exists():
            raise forms.ValidationError("Email already exists")
        return email


    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm = cleaned_data.get("confirm_password")

        if password != confirm:
            raise forms.ValidationError("Passwords do not match")
        return cleaned_data



class SignupOTPForm(forms.Form):
    otp = forms.CharField(max_length=6, required=True, widget=forms.NumberInput(attrs={'placeholder': 'Enter OTP'}))



class LoginForm(forms.Form):
    email = forms.EmailField(required=True)
    password = forms.CharField(widget=forms.PasswordInput, required=True)



class PasswordResetRequestForm(forms.Form):
    email = forms.EmailField(required=True)

class PasswordResetForm(forms.Form):
    otp = forms.CharField(max_length=6, required=True)
    new_password = forms.CharField(widget=forms.PasswordInput, required=True)
    confirm_password = forms.CharField(widget=forms.PasswordInput, required=True)

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('new_password') != cleaned_data.get('confirm_password'):
            raise forms.ValidationError("Passwords do not match")
        return cleaned_data
