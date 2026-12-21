from django.shortcuts import render

# Create your views here.



from rest_framework import viewsets
from rest_framework import filters
from .models import UserReview
from .serializers import UserReviewSerializer
class ReviewsViewSet(viewsets.ModelViewSet):
    queryset = UserReview.objects.all()
    serializer_class = UserReviewSerializer