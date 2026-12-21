from django.contrib import admin
from django.urls import include, path
from rest_framework_simplejwt.views import TokenRefreshView

from chat.media import MediaView
from accounts.views import LoginView, MeView, SetPasswordView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/login/", LoginView.as_view(), name="login"),
    path("api/auth/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("api/auth/set-password/", SetPasswordView.as_view(), name="set-password"),
    path("api/auth/me/", MeView.as_view(), name="me"),
    path("api/media/<str:token>/", MediaView.as_view(), name="chat-media"),
    path("api/", include("accounts.urls")),
    path("api/", include("tasks.urls")),
    path("api/", include("notifications.urls")),
    path("api/analytics/", include("analytics.urls")),
]
