from django.contrib import admin

from .models import GeoName


@admin.register(GeoName)
class GeoNameAdmin(admin.ModelAdmin):
    list_display = (
        "geonameid",
        "name",
        "feature_class",
        "feature_code",
        "country_code",
        "timezone",
        "population",
    )
    search_fields = (
        "name",
        "country_code",
        "alternatenames",
    )
    readonly_fields = ("modification_date",)
