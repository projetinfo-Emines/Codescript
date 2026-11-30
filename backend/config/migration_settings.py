from .settings import *
from copy import deepcopy
from getpass import getpass

DATABASES = deepcopy(DATABASES)

DATABASES["default"]["USER"] = "postgres"

DATABASES["default"]["PASSWORD"] = getpass(
    "Mot de passe PostgreSQL administrateur : "
)