from rest_framework.routers import DefaultRouter

from ..views import CrossVerificationViewSet, ValidationIssueViewSet

router = DefaultRouter(trailing_slash=True)
router.register("issues", ValidationIssueViewSet, basename="issue")
router.register("cross-verifications", CrossVerificationViewSet, basename="cross-verification")

urlpatterns = router.urls
