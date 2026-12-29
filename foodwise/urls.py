from django.urls import path
from planner import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("health/", views.health, name="health"),
    path("demo/start/", views.demo_start, name="demo_start"),
    path("demo/reset/", views.demo_reset, name="reset"),
    path("forecast/", views.forecast, name="forecast"),
    path("prep/add/", views.add_prep_record, name="add_prep"),
    path("prep/<int:record_id>/edit/", views.edit_prep_record, name="edit_prep"),
    path("inventory/move/", views.stock_move, name="stock_move"),
    path("upload/", views.upload_csv, name="upload"),
    path("sample.csv", views.sample_csv, name="sample"),
    path("export.csv", views.export_csv, name="export_csv"),
    path("report.pdf", views.export_pdf, name="export_pdf"),
    path("auth/register/", views.manager_register, name="register"),
    path("auth/login/", views.manager_login, name="login"),
    path("auth/logout/", views.manager_logout, name="logout"),
    path("dataset/", views.dataset_explorer, name="dataset"),
    path("methodology/", views.methodology, name="methodology"),
    path("api/v1/models", views.api_models, name="api_models"),
    path("api/v1/forecast", views.api_forecast, name="api_forecast"),
]
