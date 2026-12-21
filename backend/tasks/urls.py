from rest_framework.routers import DefaultRouter

from .views import LocationViewSet, TaskViewSet

router = DefaultRouter()
router.register("tasks", TaskViewSet, basename="task")
router.register("locations", LocationViewSet, basename="location")

urlpatterns = router.urls
