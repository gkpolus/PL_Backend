from django.urls import path, include
from rest_framework.routers import DefaultRouter

from pages.views import (
    IndexSeo, Contacts, WhyGo, Delivery, WhyPay, PaymentMethodBlock,
    PaymentPage, Garantiya, Wholesale, Builders, Partner, Achievements, HomeSlides,
    SiteScripts, SitemapView,
)

# PaymentWebhookViewSet,
router = DefaultRouter()
router.register(r'index_seo', IndexSeo)
router.register(r'contacts', Contacts)
router.register(r'why_go', WhyGo)
router.register(r'delivery', Delivery)
router.register(r'why_pay', WhyPay)
router.register(r'payment_blocks', PaymentMethodBlock)
router.register(r'payment_page', PaymentPage)
router.register(r'garantiya', Garantiya)
router.register(r'wholesale', Wholesale)
router.register(r'builders', Builders)
router.register(r'partner', Partner)
router.register(r'achievements', Achievements)
router.register(r'home_slides', HomeSlides)
router.register(r'site_scripts', SiteScripts)

urlpatterns = [
    path('sitemap/', SitemapView.as_view()),
    path('', include(router.urls)),
]