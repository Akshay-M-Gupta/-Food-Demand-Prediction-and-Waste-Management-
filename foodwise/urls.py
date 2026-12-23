from django.urls import path
from planner import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("upload/", views.upload, name="upload"),
    path("reset/", views.reset, name="reset"),
    path("forecast/", views.forecast, name="forecast"),
    path("sample.csv", views.sample, name="sample"),
]
