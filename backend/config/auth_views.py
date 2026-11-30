from rest_framework_simplejwt.views import TokenBlacklistView
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

from .throttles import (
    LoginThrottle,
    TokenRefreshThrottle,
    TokenVerifyThrottle,
)


class SecureTokenObtainPairView(TokenObtainPairView):

    throttle_classes = [LoginThrottle]


class SecureTokenRefreshView(TokenRefreshView):

    throttle_classes = [TokenRefreshThrottle]


class SecureTokenVerifyView(TokenVerifyView):

    throttle_classes = [TokenVerifyThrottle]
class SecureTokenBlacklistView(TokenBlacklistView):

    throttle_classes = [TokenRefreshThrottle]