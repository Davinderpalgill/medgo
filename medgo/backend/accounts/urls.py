from rest_framework.routers import DefaultRouter

from .views import StaffRoleViewSet, UserViewSet

router = DefaultRouter()
router.register("staff-roles", StaffRoleViewSet, basename="staff-role")
router.register("users", UserViewSet, basename="user")

urlpatterns = router.urls
