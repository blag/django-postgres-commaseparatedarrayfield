from django.db import models

from pg_commaseparatedarrayfield.fields import CommaSeparatedArrayField


class GeoName(models.Model):
    geonameid = models.IntegerField(primary_key=True)
    name = models.CharField(db_index=True, max_length=200)
    asciiname = models.CharField(max_length=200)
    alternatenames = CommaSeparatedArrayField(models.CharField())
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    feature_class = models.CharField(max_length=1)
    feature_code = models.CharField(max_length=10)
    country_code = models.CharField(blank=True, null=True, default=None, max_length=2)
    cc2 = CommaSeparatedArrayField(models.CharField())
    admin1 = models.CharField(blank=True, null=True, default=None, max_length=20)
    admin2 = models.CharField(blank=True, null=True, default=None, max_length=80)
    admin3 = models.CharField(blank=True, null=True, default=None, max_length=20)
    admin4 = models.CharField(blank=True, null=True, default=None, max_length=20)
    population = models.BigIntegerField(blank=True, null=True, default=None)
    elevation = models.IntegerField(blank=True, null=True, default=None)
    dem = models.IntegerField(blank=True, null=True, default=None)
    timezone = models.CharField(blank=True, null=True, default=None, max_length=40)
    modification_date = models.DateField(auto_now=True)
    children = models.ManyToManyField(
        "self",
        related_name="parents",
        symmetrical=False,
        through="GeoNameRelation",
        through_fields=("parent", "child"),
    )

    class Meta:
        verbose_name = "GeoName"

    def __str__(self):
        return self.name


class GeoNameRelation(models.Model):
    pk = models.CompositePrimaryKey("parent_id", "child_id")
    parent = models.ForeignKey(GeoName, on_delete=models.CASCADE, related_name="+")
    child = models.ForeignKey(GeoName, on_delete=models.CASCADE, related_name="+")
    type = models.CharField(blank=True, db_column="type", default=None, null=True)

    class Meta:
        unique_together = ("parent", "child")
