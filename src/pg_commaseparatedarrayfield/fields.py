import csv
import io

from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.forms import SimpleArrayField
from django.core.exceptions import ValidationError
from django.contrib.postgres.utils import prefix_validation_error


__all__ = ["CommaSeparatedArrayField", "CommaSeparatedArrayFormField"]


def _parse_comma_separated(value):
    """Parse a comma-separated string, respecting double-quoted fields.

    Uses the standard CSV convention: an item may contain commas if it is
    wrapped in double quotes, e.g. ``paris,"quoted, with commas",tokyo``.
    Each item is stripped of surrounding whitespace; empty items are removed.
    """
    reader = csv.reader(io.StringIO(value))
    try:
        row = next(reader)
    except StopIteration:
        return []
    return [sitem for item in row if (sitem := item.strip())]


class CommaSeparatedArrayField(ArrayField):
    def __init__(self, base_field, *args, **kwargs):
        # Ensure default is a callable to avoid mutable default argument issues
        if "default" not in kwargs:
            kwargs["default"] = list
        super().__init__(base_field, *args, **kwargs)

    def to_python(self, value):
        if value is None:
            return None

        # If it's already a list/tuple (e.g., from database or manual assignment),
        # let ArrayField handle standard validation
        if isinstance(value, (list, tuple)):
            return super().to_python(value)

        # Handle comma-separated strings (csv-aware for quoted fields)
        if isinstance(value, str):
            return super().to_python(_parse_comma_separated(value))

        # Fallback for other types
        return super().to_python(value)

    def pre_save(self, model_instance, add):
        """Normalize the attribute to a list before it enters the save path.

        Django's SQL compiler calls pre_save() to get the field value from
        the model instance. If the user set a raw string (e.g.
        ``obj.alternatenames = "a, b, c"``), we parse it into a list here
        and write it back to the instance so the in-memory state matches
        what will be persisted.
        """
        value = getattr(model_instance, self.attname)
        if isinstance(value, str):
            value = _parse_comma_separated(value)
            setattr(model_instance, self.attname, value)
        return value

    def get_db_prep_save(self, value, connection):
        """Parse comma-separated strings before they reach PostgreSQL.

        Defense-in-depth: if a string somehow slips through pre_save (e.g.
        a raw SQL save or a code path that bypasses pre_save), parse it
        here before ArrayField.get_db_prep_save() would pass it to
        PostgreSQL as-is.
        """
        if isinstance(value, str):
            value = _parse_comma_separated(value)
        return super().get_db_prep_save(value, connection)

    def formfield(self, **kwargs):
        kwargs.setdefault("form_class", CommaSeparatedArrayFormField)
        return super().formfield(**kwargs)


class CommaSeparatedArrayFormField(SimpleArrayField):
    """Form field that parses comma-separated values with csv-aware logic.

    On display, items containing the delimiter are double-quoted so the
    value round-trips correctly through the form.
    """

    def to_python(self, value):
        if isinstance(value, list):
            items = value
        elif value:
            items = _parse_comma_separated(value)
        else:
            items = []

        errors = []
        values = []
        for index, item in enumerate(items):
            try:
                values.append(self.base_field.to_python(item))
            except ValidationError as error:
                errors.append(
                    prefix_validation_error(
                        error,
                        prefix=self.error_messages["item_invalid"],
                        code="item_invalid",
                        params={"nth": index + 1},
                    )
                )
        if errors:
            raise ValidationError(errors)
        return values

    def prepare_value(self, value):
        if isinstance(value, list):
            return self.delimiter.join(
                self._prepare_item(str(self.base_field.prepare_value(v)))
                for v in value
            )
        return value

    def _prepare_item(self, s):
        """Quote items that contain the delimiter for unambiguous round-tripping."""
        if self.delimiter in s:
            return '"{}"'.format(s.replace('"', '""'))
        return s
