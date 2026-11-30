from .settings import *
from copy import deepcopy

DATABASES = deepcopy(DATABASES)

DATABASES["default"]["TEST"] = {
    "NAME": "test_um6p_formations",
}

TEST_RUNNER = "config.test_runner.UM6PTestRunner"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]