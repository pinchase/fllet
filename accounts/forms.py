from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm


ACCOUNT_ROLE_CHOICES = (
    ("Administrator", "Administrator — full application access"),
    ("Data Entry Officer", "Data Entry Officer — operational submissions"),
)


class AccountCreationForm(UserCreationForm):
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=False)
    role = forms.ChoiceField(choices=ACCOUNT_ROLE_CHOICES, initial="Data Entry Officer")

    class Meta:
        model = get_user_model()
        fields = ("username", "first_name", "last_name", "email")

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            user.groups.set([self._role_group])
        return user

    @property
    def _role_group(self):
        from django.contrib.auth.models import Group

        group, _ = Group.objects.get_or_create(name=self.cleaned_data["role"])
        return group
