from .settings import *
from copy import deepcopy
from getpass import getpass

DATABASES = deepcopy(DATABASES)

DATABASES["default"]["USER"] = "postgres"

DATABASES["default"]["PASSWORD"] = getpass(
    "Mot de passe PostgreSQL pour les tests : "
)

DATABASES["default"]["TEST"] = {
    "NAME": "test_um6p_formations"
}

TEST_RUNNER = "config.test_runner.UM6PTestRunner"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher"
]

REST_FRAMEWORK = deepcopy(REST_FRAMEWORK)

REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
    "login": "1000/minute",
    "token_refresh": "1000/minute",
    "token_verify": "1000/minute",
}