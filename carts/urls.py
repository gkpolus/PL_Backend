from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import CartDetailView, transferCartToDatabase, AddToCart, Delete, CartsList, CartItemViewSet

router = DefaultRouter()
router.register(r'carts/list', CartsList)
router.register(r'carts/cart-items', CartItemViewSet, basename='cart-item')
# urlpatterns = [
#     path('', include(router.urls)),
# ]
urlpatterns = [
    path('carts/', CartDetailView.as_view()),
    # path('carts/list/', CartsList.as_view({'get': 'list'})),
    # path('carts/list/<int:id>/', CartsList.as_view({'get': 'list'})),
    path('carts/update/', transferCartToDatabase.as_view()),
    path('carts/add/', AddToCart.as_view()),
    path('carts/delete/', Delete.as_view()),
] + router.urls