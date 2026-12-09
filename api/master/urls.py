from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


def health(_request):
    return JsonResponse({"status": "ok"})


api_v1 = [
    path("auth/", include("accountsio.django_rest.urls")),
    path("", include("documentsio.django_rest.urls")),
    path("", include("extractionio.django_rest.urls")),
    path("", include("validationio.django_rest.urls")),
    path("", include("searchio.django_rest.urls")),
]

urlpatterns = [
    # The API has no HTML home page, so the root shows the interactive Swagger docs.
    path("", SpectacularSwaggerView.as_view(url_name="schema"), name="home"),
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("api/v1/", include(api_v1)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
