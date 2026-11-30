from rest_framework.throttling import SimpleRateThrottle


class LoginThrottle(SimpleRateThrottle):

    scope = "login"

    def get_cache_key(self, request, view):

        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


class TokenRefreshThrottle(LoginThrottle):

    scope = "token_refresh"


class TokenVerifyThrottle(LoginThrottle):

    scope = "token_verify"