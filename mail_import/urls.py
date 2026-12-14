from django.urls import path

from . import views


app_name = "mail_import"

urlpatterns = [
    path(
        "gmail/run/",
        views.run_gmail_import,
        name="run-gmail",
    ),
]
