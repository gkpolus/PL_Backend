from rest_framework import serializers

from reviews.models import UserReview
from users.serializers import CustomUserSerializer


class UserReviewSerializer(serializers.ModelSerializer):
    user = CustomUserSerializer(read_only=True)
    class Meta:
        model = UserReview
        fields = '__all__'