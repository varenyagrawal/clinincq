from django.urls import path
from . import views

urlpatterns = [
    path("", views.public_display, name="public_display"),
    path("display/", views.display_board, name="display_board"),
    path("events/", views.sse_events, name="sse_events"),

    path("api/serving-names/", views.serving_names, name="serving_names"),

    path("token/pin/", views.receptionist_pin, name="receptionist_pin"),
    path("token/", views.token_issue, name="token_issue"),
    path("token/logout/", views.receptionist_logout, name="receptionist_logout"),

    path("doctor/junior/", views.doctor_junior, name="doctor_junior"),
    path("doctor/senior/", views.doctor_senior, name="doctor_senior"),

    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("change-password/", views.change_password, name="change_password"),
    path("reset/", views.reset_day, name="reset_day"),
]
