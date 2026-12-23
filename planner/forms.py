from django import forms


class ForecastForm(forms.Form):
    date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    expected_visitors = forms.IntegerField(min_value=0, max_value=100000)
    holiday = forms.BooleanField(required=False)
    event = forms.BooleanField(required=False)


class UploadForm(forms.Form):
    file = forms.FileField(widget=forms.ClearableFileInput(attrs={"accept": ".csv,text/csv"}))
