from importlib import metadata

from .fields import *  # noqa: F403

# Fall back for development checkouts where the package isn't installed yet.
try:
    __version__ = metadata.version("django-postgres-commaseparatedarrayfield")
except metadata.PackageNotFoundError:
    __version__ = "0.0.0"
