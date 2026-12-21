from django.contrib import admin
from unfold.admin import ModelAdmin

# Register your models here.

from .models import UserReview
@admin.register(UserReview)
class UserReviewAdmin(ModelAdmin):
    list_display = ('user', 'created_at', 'is_published')
    search_fields = ('user__username', 'text')
    list_filter = ('is_published',)
    save_as = True