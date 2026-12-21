from django.urls import path

from backups import views

urlpatterns = [
    path('', views.BackupListView.as_view()),
    path('<int:pk>/', views.BackupDetailView.as_view()),
    path('<int:pk>/download/', views.BackupDownloadView.as_view()),
]
