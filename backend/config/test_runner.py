from pathlib import Path
import subprocess

from django.db import connection
from django.test.runner import DiscoverRunner


class UM6PTestRunner(DiscoverRunner):

    def setup_databases(self, **kwargs):

        old_config = super().setup_databases(**kwargs)

        try:
            self.install_business_schema()
        except Exception:
            self.teardown_databases(old_config)
            raise

        return old_config

    def install_business_schema(self):

        db = connection.settings_dict
        db_name = db["NAME"]

        # Protection de la base principale
        if db_name != "test_um6p_formations":
            raise RuntimeError(
                "Installation SQL interdite sur cette base."
            )

        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            if cursor.fetchone()[0] != "test_um6p_formations":
                raise RuntimeError("Base de test incorrecte.")

        sql_dir = Path(__file__).resolve().parent.parent / "database"

        psql = Path(
            r"C:\Program Files\PostgreSQL\18\bin\psql.exe"
        )

        if not psql.exists():
            raise RuntimeError("Executable psql introuvable.")

        import os

        env = os.environ.copy()
        env["PGPASSWORD"] = str(db["PASSWORD"])

        for filename in ["extensions.sql", "schema.sql"]:

            subprocess.run(
                [
                    str(psql),
                    "-h", str(db["HOST"]),
                    "-p", str(db["PORT"]),
                    "-U", str(db["USER"]),
                    "-d", db_name,
                    "-v", "ON_ERROR_STOP=1",
                    "--single-transaction",
                    "-f", str(sql_dir / filename),
                ],
                env=env,
                check=True,
            )

        print("Tables metier de test installees.")
        