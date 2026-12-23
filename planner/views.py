from datetime import date, timedelta
from django.http import FileResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from .dataset import MAX_BYTES, SAMPLE_PATH, parse_csv, sample_records
from .forecasting import analyze, predict
from .forms import ForecastForm, UploadForm


def active_rows(request):
    if "records" in request.session:
        return request.session["records"], "Uploaded historical data (unverified)"
    return sample_records(), "Synthetic demonstration data"


def render_dashboard(request, *, upload_form=None, forecast_form=None, forecast_result=None):
    rows, source = active_rows(request)
    report = analyze(rows)
    waste = sum(row["prepared"] - row["served"] for row in rows)
    prepared = sum(row["prepared"] for row in rows)
    latest = rows[-14:]
    peak = max(1, *(max(row["prepared"], row["served"] + row["unserved"]) for row in latest))
    chart = [{"date": row["date"][5:], "prepared": 100 * row["prepared"] / peak,
              "demand": 100 * (row["served"] + row["unserved"]) / peak,
              "prepared_count": row["prepared"], "demand_count": row["served"] + row["unserved"]}
             for row in latest]
    return render(request, "planner/dashboard.html", {
        "source": source, "count": len(rows), "prepared": prepared, "waste": waste,
        "waste_rate": 100 * waste / prepared if prepared else 0,
        "shortage": sum(row["unserved"] for row in rows), "report": report, "chart": chart,
        "upload_form": upload_form if upload_form is not None else UploadForm(),
        "forecast_form": forecast_form if forecast_form is not None else ForecastForm(initial={
            "date": max(date.today(), date.fromisoformat(rows[-1]["date"]) + timedelta(days=1)),
            "expected_visitors": rows[-1]["expected_visitors"]}),
        "forecast_result": forecast_result,
        "latest_date": rows[-1]["date"],
    })


def dashboard(request):
    return render_dashboard(request)


@require_POST
def upload(request):
    form = UploadForm(request.POST, request.FILES)
    if form.is_valid():
        file = form.cleaned_data["file"]
        try:
            if file.size > MAX_BYTES:
                raise ValueError("CSV must be at most 1 MB.")
            request.session["records"] = parse_csv(file.read())
            return redirect("dashboard")
        except ValueError as exc:
            form.add_error("file", str(exc))
    return render_dashboard(request, upload_form=form)


@require_POST
def reset(request):
    request.session.pop("records", None)
    return redirect("dashboard")


@require_POST
def forecast(request):
    form = ForecastForm(request.POST)
    rows, _ = active_rows(request)
    result = None
    if form.is_valid():
        data = form.cleaned_data
        if data["date"] <= date.fromisoformat(rows[-1]["date"]):
            form.add_error("date", "Choose a date after the latest historical record.")
        else:
            scenario = {**data, "date": data["date"].isoformat()}
            quantity, model = predict(rows, scenario)
            result = {"quantity": quantity, "model": model, "date": scenario["date"]}
    return render_dashboard(request, forecast_form=form, forecast_result=result)


def sample(request):
    return FileResponse(SAMPLE_PATH.open("rb"), as_attachment=True, filename="synthetic_canteen.csv")
