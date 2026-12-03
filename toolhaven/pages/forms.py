from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, SetPasswordForm, UserCreationForm
from django.contrib.auth.models import User

from core.models import OrderItem, Product, ReturnRequest

INPUT_CLASSES = (
    "w-full rounded-2xl border border-haven-navy bg-[#cdcdd1] px-4 py-2.5 text-base sm:px-5 sm:py-3 sm:text-lg "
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
        fields = ("name", "description", "category", "price", "stock", "image", "is_active")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "category": forms.TextInput(attrs={"list": "category-list", "placeholder": "e.g. Hand Tools"}),
        }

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

    def clean_category(self):
        value = " ".join(self.cleaned_data.get("category", "").split())
        # Reuse the spelling of an existing category, so "hand tools" matches "Hand Tools".
        for existing in Product.objects.exclude(category="").values_list("category", flat=True).distinct():
            if existing.lower() == value.lower():
                return existing
        return value


class PaymentProofForm(forms.Form):
    reference_number = forms.CharField(max_length=60, label="Reference number")
    proof = forms.ImageField(label="Screenshot of your receipt")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reference_number"].widget.attrs.update(
            {"class": INPUT_CLASSES, "placeholder": "Reference or transaction number"}
        )
        self.fields["proof"].widget.attrs.update({"class": "block w-full text-sm", "accept": "image/*"})

    def clean_proof(self):
        proof = self.cleaned_data["proof"]
        if proof.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Image is too big. Use a file under 5 MB.")
        return proof


class ReturnRequestForm(forms.Form):
    lines = forms.ModelMultipleChoiceField(
        queryset=OrderItem.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        label="Items",
        error_messages={"required": "Choose at least one item."},
    )
    kind = forms.ChoiceField(choices=ReturnRequest.Kind.choices, widget=forms.RadioSelect, initial="return")
    reason = forms.ChoiceField(choices=ReturnRequest.Reason.choices)
    details = forms.CharField(required=False, max_length=1000, widget=forms.Textarea(attrs={"rows": 4}))
    photo = forms.ImageField(required=False)

    def __init__(self, *args, items=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["lines"].queryset = items if items is not None else OrderItem.objects.none()
        self.fields["lines"].label_from_instance = lambda obj: f"{obj.quantity} × {obj.product_name} (₱{obj.subtotal:,.2f})"
        self.fields["lines"].widget.attrs["class"] = "h-5 w-5 rounded border-haven-navy"
        self.fields["kind"].widget.attrs["class"] = "h-5 w-5 accent-haven-navy"
        self.fields["reason"].widget.attrs["class"] = INPUT_CLASSES
        self.fields["details"].widget.attrs.update(
            {"class": INPUT_CLASSES, "placeholder": "Tell us what happened (optional)"}
        )
        self.fields["photo"].widget.attrs.update({"class": "block w-full text-sm", "accept": "image/*"})

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if photo and photo.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Image is too big. Use a file under 5 MB.")
        return photo


class StyledPasswordResetForm(PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].widget.attrs.update(
            {"class": INPUT_CLASSES, "placeholder": "Enter your email address", "autocomplete": "email"}
        )


class StyledSetPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = INPUT_CLASSES
        self.fields["new_password1"].widget.attrs["placeholder"] = "Enter your new password"
        self.fields["new_password2"].widget.attrs["placeholder"] = "Enter it again"