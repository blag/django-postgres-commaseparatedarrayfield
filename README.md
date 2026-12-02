# django-postgres-commaseparatedarrayfield

A Django model field for PostgreSQL `ArrayField` that accepts and parses comma-separated string input.

Django's built-in `ArrayField` expects a Python list (or JSON-encoded string) — it has no way to accept the "a, b, c"
format that comes from CSV imports, Excel cells, or user pastes. `CommaSeparatedArrayField` fills that gap by
overriding `to_python()` to split on commas, strip whitespace, and discard empty segments.

## Features

- **Drop-in replacement** for `django.contrib.postgres.fields.ArrayField`.
- **Comma-separated parsing**: accepts `"Paris, Paris9, Paris XI"` as input and stores
  `["Paris", "Paris9", "Paris XI"]`.
- **Quoted values**: items containing commas can be wrapped in double quotes — `paris,"Paris, XI",Paris9` →
  `["paris", "Paris, XI", "Paris9"]`.
- **Form-aware**: ships a `CommaSeparatedArrayFormField` that round-trips values correctly through Django forms and the
  admin, quoting any item that contains the delimiter.
- **Smart input handling**: lists, tuples, and `None` pass through unchanged; only strings are split.
- **Safe default**: injects `default=list` automatically so new model instances start with an empty array.
- **Fully tested** with pytest + pytest-django (100% branch coverage).

## Installation

```bash
pip install django-postgres-commaseparatedarrayfield
```

```bash
poetry add django-postgres-commaseparatedarrayfield
```

```bash
uv add django-postgres-commaseparatedarrayfield
```

## Usage

### Model definition

```python
from django.db import models
from pg_commaseparatedarrayfield import CommaSeparatedArrayField

class GeoName(models.Model):
    name = models.CharField(max_length=200)
    alternatenames = CommaSeparatedArrayField(models.CharField())
```

No `default=` is required -- the field defaults to an empty list (`[]`) automatically -- but it can still be specified
if you need:

```python
from django.db import models
from pg_commaseparatedarrayfield import CommaSeparatedArrayField

def alternatenames_default():
    return ["Lutece"]

class GeoName(models.Model):
    name = models.CharField(max_length=200)
    alternatenames = CommaSeparatedArrayField(models.CharField(), default=alternatenames_default)
```

### Saving with a comma-separated string

```python
from examples.models import GeoName

obj = GeoName(
    name="Paris",
    alternatenames="Paris, Paris9, Paris XI",
)
obj.save()

# The field is parsed on assignment/initialization:
print(obj.alternatenames)  # ["Paris", "Paris9", "Paris XI"]
```

### Saving with a list (still works)

```python
obj = GeoName(
    name="London",
    alternatenames=["London", "Lundin"],
)
obj.save()
```

### Values containing commas

If an individual value contains a comma, wrap it in double quotes (standard CSV convention):

```python
obj = GeoName(
    name="Paris",
    alternatenames='Paris,"Paris, XI",Paris9',
)
obj.save()

print(obj.alternatenames)  # ["Paris", "Paris, XI", "Paris9"]
```

In Django forms and the admin, values with embedded commas are automatically quoted on display and parsed with the same
convention on submit:

```
HTML input value:  Paris,"Paris, XI",Paris9
```

### Loading from the database

Values are returned as lists, just like the standard `ArrayField`:

```python
obj = GeoName.objects.get(name="Paris")
print(obj.alternatenames)  # ["Paris", "Paris, XI", "Paris9"]
```

### NULL handling

```python
obj = GeoName(name="Test", alternatenames=None)
obj.save()  # stored as NULL, not an empty array
```

## How it works

### Model field — `to_python()`

`CommaSeparatedArrayField` extends `ArrayField` and overrides `to_python()` using Python's `csv` module for parsing:

| Input | Behavior |
| ----- | ------- |
| `None` | Returns `None` (field is NULL) |
| `list` / `tuple` | Passed through to `ArrayField.to_python()` unchanged |
| `str` | Parsed with `csv.reader`, each item stripped of surrounding whitespace, empty items discarded |
| Any other type | Passed through to `ArrayField.to_python()` |

The `csv`-based parser understands standard CSV quoting: an item wrapped in double quotes may contain the delimiter
(comma) without being split.

### Form field — `CommaSeparatedArrayFormField`

`CommaSeparatedArrayField.formfield()` returns a `CommaSeparatedArrayFormField` (a subclass of Django's
`SimpleArrayField`). This ensures the form and admin use the same csv-aware parsing, and that values containing commas
are double-quoted when rendered into the HTML input for unambiguous round-tripping.

You can also use the form field directly in a `ModelForm` if you need to customize the delimiter:

```python
from django import forms
from pg_commaseparatedarrayfield import CommaSeparatedArrayFormField

class GeoNameForm(forms.ModelForm):
    class Meta:
        model = GeoName
        fields = ["name", "alternatenames"]

    alternatenames = CommaSeparatedArrayFormField(
        base_field=forms.CharField(max_length=200),
        delimiter=", ",
    )
```

## Requirements

- Python 3.12+
- Django 5.2, 6.0, or 6.1
- PostgreSQL (via `psycopg[binary]`)

## Development

```bash
# Install dependencies (creates .venv)
uv sync

# Run tests
uv run pytest

# Run with example app
uv run python manage.py runserver
```

Tests that require a live PostgreSQL database are skipped automatically. To run the full suite including DB integration
tests, set the environment variables:

```bash
export DB_DATABASE=mydb
export DB_USERNAME=myuser
export DB_PASSWORD=mypass
uv run pytest
```

## License

MIT
