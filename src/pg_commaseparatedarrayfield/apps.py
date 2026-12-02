from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class PostgresCommaSeparatedArrayFieldConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "pg_commaseparatedarrayfield"
    verbose_name = _("PostgreSQL CommaSeparatedArrayField")
