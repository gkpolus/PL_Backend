from django.urls import path
from . import views

app_name = "dobropolus"
urlpatterns = [
    path("access/", views.Access.as_view(), name="access"),
    path("report/", views.Report.as_view(), name="report"),
    path("transfers/", views.Register.as_view(), name="register"),
    path("transfers/<uuid:pk>/", views.Edit.as_view(), name="edit"),
    path("transfers/<uuid:pk>/status/", views.Status.as_view(), name="status"),
    path("transfers/<uuid:pk>/receipt/", views.Download.as_view(), name="receipt"),
    path("transfers/<uuid:pk>/history/", views.History.as_view(), name="history"),
]
