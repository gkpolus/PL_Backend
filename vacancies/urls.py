from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import VacancyApplicationViewSet, VacancyViewSet, VacancyViewSetSlug, update_vacancy_raw

router = DefaultRouter()
router.register(r'vacancy-applications', VacancyApplicationViewSet, basename='vacancy_applications')
router.register(r'vacancies_slug', VacancyViewSetSlug, basename='vacancies_slug')
router.register(r'vacancies', VacancyViewSet, basename='vacancies')

urlpatterns = [
    path('', include(router.urls)),
    path('vacancies/<int:pk>/update-raw/', update_vacancy_raw, name='vacancy-update-raw'),
]
