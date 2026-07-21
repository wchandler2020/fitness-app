"""
workouts/urls.py
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import NutritionAnalyzeView, NutritionLogViewSet, WorkoutSummaryViewSet

router = DefaultRouter()
router.register("workouts", WorkoutSummaryViewSet, basename="workout")
router.register("nutrition", NutritionLogViewSet, basename="nutrition")

urlpatterns = [
    # Must come before the router include, or "analyze" gets swallowed
    # by the nutrition ViewSet's {pk} detail route.
    path("nutrition/analyze/", NutritionAnalyzeView.as_view(), name="nutrition-analyze"),
    path("", include(router.urls)),
]


# ─────────────────────────────────────────────
# config/urls.py — add this include alongside the accounts one
# ─────────────────────────────────────────────
#
# urlpatterns = [
#     path("admin/", admin.site.urls),
#     path("api/v1/auth/", include("accounts.urls")),
#     path("api/v1/", include("workouts.urls")),
# ] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)