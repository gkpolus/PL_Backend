from rest_framework import serializers

from .models import Vacancy, VacancyApplication


class VacancySerializer(serializers.ModelSerializer):
    class Meta:
        model = Vacancy
        fields = [
            'id',
            'title',
            'slug',
            'city',
            'salary_from',
            'salary_to',
            'employment_type',
            'short_description',
            'content',
            'is_published',
            'position',
            'created_at',
            'image',
            'seo_tags',
            'seo_description',
            'seo_keywords',
            'seo_title',
            'alt_image',
            'title_image',
            'meta_robots',
        ]


class VacancyApplicationSerializer(serializers.ModelSerializer):
    vacancy_title = serializers.CharField(source='vacancy.title', read_only=True)
    vacancy_slug = serializers.CharField(source='vacancy.slug', read_only=True)

    class Meta:
        model = VacancyApplication
        fields = [
            'id',
            'vacancy',
            'vacancy_title',
            'vacancy_slug',
            'user_name',
            'phone',
            'email',
            'text',
            'resume',
            'status',
            'creation_date',
            'page',
        ]
        read_only_fields = ['status', 'creation_date']
