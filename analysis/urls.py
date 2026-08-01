from django.urls import path
from . import views

app_name = "analysis"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("api/analyze/", views.analyze, name="analyze"),
    path("api/feedback/", views.feedback, name="feedback"),
]
