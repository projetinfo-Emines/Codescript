from django.contrib import admin
from django.urls import path, include
from .auth_views import SecureTokenBlacklistView

from .auth_views import (
    SecureTokenObtainPairView,
    SecureTokenRefreshView,
    SecureTokenVerifyView,
)

from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)

urlpatterns = [
    path('admin/', admin.site.urls),

    path('api/', include('formations.urls')),
    path('api/agent-inbox/', include('agent_inbox.urls')),

    # Authentification JWT

    path(
        'api/token/',
        SecureTokenObtainPairView.as_view(),
        name='token_obtain_pair'
    ),

    path(
        'api/token/refresh/',
        SecureTokenRefreshView.as_view(),
        name='token_refresh'
    ),

    path(
        'api/token/verify/',
        SecureTokenVerifyView.as_view(),
        name='token_verify'
    ),

    # Documentation

    path(
        'api/schema/',
        SpectacularAPIView.as_view(),
        name='schema'
    ),

    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(
            url_name='schema'
        ),
        name='swagger-ui'
    ),

    path(
        'api/redoc/',
        SpectacularRedocView.as_view(
            url_name='schema'
        ),
        name='redoc'
    ),
    path(
    'api/token/logout/',
    SecureTokenBlacklistView.as_view(),
    name='token_logout'
),
]