from django import forms

from apps.accounts.models import User

from .models import Centre


class CentreMembershipAssignForm(forms.Form):
    user = forms.ModelChoiceField(
        queryset=User.objects.none(),
        label="User",
        empty_label="Select user",
    )
    make_default = forms.BooleanField(required=False, label="Set as default centre")

    def __init__(self, *args, centre: Centre | None = None, **kwargs):
        kwargs.setdefault("auto_id", "id_centre_membership_%s")
        super().__init__(*args, **kwargs)
        self.centre = centre
        self.fields["user"].queryset = User.objects.filter(is_active=True).order_by(
            "username"
        )
        self.fields["user"].widget.attrs["class"] = "form-select"
        self.fields["make_default"].widget.attrs["class"] = "form-check-input"


class CentreSelectForm(forms.Form):
    centre = forms.ModelChoiceField(
        queryset=Centre.objects.none(),
        label="Centre",
        empty_label=None,
    )

    def __init__(self, *args, centres=None, **kwargs):
        kwargs.setdefault("auto_id", "id_centre_select_%s")
        super().__init__(*args, **kwargs)
        qs = centres if centres is not None else Centre.objects.none()
        self.fields["centre"].queryset = qs
        self.fields["centre"].widget.attrs["class"] = "form-select"
