from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from core.models import Product

INPUT_CLASSES = (
    "w-full rounded-2xl border border-haven-navy bg-[#cdcdd1] px-5 py-3 text-lg "
    "placeholder-neutral-500 focus:outline-none focus:ring-2 focus:ring-haven-blue"
)


class StyledAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = INPUT_CLASSES
        self.fields["username"].widget.attrs["placeholder"] = "Enter your username"
        self.fields["password"].widget.attrs["placeholder"] = "Enter your password"


class SignupForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = INPUT_CLASSES


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ("name", "description", "price", "stock", "image", "is_active")
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name == "is_active":
                field.widget.attrs["class"] = "h-5 w-5 rounded border-haven-navy"
            elif name == "image":
                field.widget.attrs.update(
                    {"class": "block w-full text-sm", "accept": "image/*", "data-preview": "#image-preview"}
                )
            else:
                field.widget.attrs["class"] = INPUT_CLASSES
