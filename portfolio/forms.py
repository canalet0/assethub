from typing import Any

from crispy_forms.helper import FormHelper
from crispy_forms.layout import Submit
from django import forms

from portfolio.models import Asset, Transaction


class AssetForm(forms.ModelForm):  # type: ignore[type-arg]
    class Meta:
        model = Asset
        fields = ["ticker", "name", "asset_class", "sector", "broker", "notes"]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.add_input(Submit("submit", "Salvar", css_class="btn btn-primary"))


class TransactionForm(forms.ModelForm):  # type: ignore[type-arg]
    class Meta:
        model = Transaction
        fields = ["transaction_type", "date", "quantity", "price", "fees", "notes"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.add_input(Submit("submit", "Salvar", css_class="btn btn-primary"))
