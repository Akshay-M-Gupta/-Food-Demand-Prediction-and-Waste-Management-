from django import forms
from .models import DailyPrepRecord, Ingredient, MenuItem, StockMovement


class DemandForecastForm(forms.Form):
    week = forms.IntegerField(min_value=1, max_value=260, initial=146, label="Operating Week")
    category = forms.ChoiceField(label="Meal Category")
    cuisine = forms.ChoiceField(label="Cuisine")
    center_type = forms.ChoiceField(label="Center Type")
    op_area = forms.FloatField(min_value=0.5, max_value=20.0, initial=4.0, label="Service Area (km²)")
    base_price = forms.FloatField(min_value=1.0, max_value=2000.0, initial=250.0, label="Base Price")
    checkout_price = forms.FloatField(min_value=1.0, max_value=2000.0, initial=220.0, label="Checkout Price")
    emailer_for_promotion = forms.BooleanField(required=False, label="Email promotion")
    homepage_featured = forms.BooleanField(required=False, label="Featured on homepage")
    menu_item_id = forms.ChoiceField(required=False, label="Map Ingredients to Menu Recipe")

    def __init__(self, *args, categories=(), cuisines=(), center_types=(), menu_items=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].choices = [(c, c) for c in categories]
        self.fields["cuisine"].choices = [(c, c) for c in cuisines]
        self.fields["center_type"].choices = [(c, c) for c in center_types]
        self.fields["menu_item_id"].choices = [("", "-- Optional Recipe Check --")] + [(str(m.id), m.name) for m in menu_items]


class PrepRecordForm(forms.ModelForm):
    class Meta:
        model = DailyPrepRecord
        fields = [
            "record_date", "menu_item", "expected_attendance", "actual_attendance",
            "prepared_meals", "consumed_meals", "discarded_meals", "cost_per_meal", "notes",
        ]
        widgets = {"record_date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, session_key: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["menu_item"].queryset = MenuItem.objects.filter(session_key=session_key, is_active=True)

    def clean(self):
        cleaned = super().clean()
        prep = cleaned.get("prepared_meals") or 0
        cons = cleaned.get("consumed_meals") or 0
        disc = cleaned.get("discarded_meals") or 0
        if cons > prep:
            raise forms.ValidationError("Consumed meals cannot exceed prepared meals.")
        if disc > (prep - cons):
            raise forms.ValidationError("Confirmed discarded meals cannot exceed leftover meals (prepared - consumed).")
        return cleaned


class StockMovementForm(forms.Form):
    ingredient = forms.ModelChoiceField(queryset=Ingredient.objects.none())
    movement_type = forms.ChoiceField(choices=StockMovement.TYPES)
    quantity = forms.FloatField(min_value=0.01)
    note = forms.CharField(max_length=180, required=False)

    def __init__(self, *args, session_key: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ingredient"].queryset = Ingredient.objects.filter(session_key=session_key)


class UploadCSVForm(forms.Form):
    file = forms.FileField(widget=forms.ClearableFileInput(attrs={"accept": ".csv,text/csv"}))
