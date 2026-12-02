import os
import pytest

from django import forms
from django.core.exceptions import ValidationError
from django.db import models

from pg_commaseparatedarrayfield import (
    CommaSeparatedArrayField,
    CommaSeparatedArrayFormField,
)


def make_field(**kwargs):
    """Helper to create a CommaSeparatedArrayField with a CharField base."""
    kwargs.setdefault("base_field", models.CharField(max_length=200))
    return CommaSeparatedArrayField(**kwargs)


def make_form_field(**kwargs):
    """Helper to create a CommaSeparatedArrayFormField with a CharField base."""
    kwargs.setdefault("base_field", forms.CharField(max_length=200))
    return CommaSeparatedArrayFormField(**kwargs)


class TestInit:
    def test_default_is_list_when_not_specified(self):
        field = CommaSeparatedArrayField(models.CharField())
        assert field.default is list

    def test_user_provided_default_is_preserved(self):
        def rtn_list():
            return ["a"]
        field = CommaSeparatedArrayField(models.CharField(), default=rtn_list)
        assert field.default is rtn_list
        assert field.get_default() == ["a"]

    def test_user_provided_empty_list_default(self):
        field = CommaSeparatedArrayField(models.CharField(), default=[])
        assert field.default == []


# ===========================================================================
# to_python — None handling
# ===========================================================================


class TestToPythonNone:
    def test_none_returns_none(self):
        field = make_field()
        assert field.to_python(None) is None


# ===========================================================================
# to_python — list / tuple passthrough
# ===========================================================================


class TestToPythonListTuple:
    def test_list_is_passed_through(self):
        field = make_field()
        assert field.to_python(["a", "b", "c"]) == ["a", "b", "c"]

    def test_empty_list(self):
        field = make_field()
        assert field.to_python([]) == []

    def test_tuple_is_passed_through(self):
        field = make_field()
        assert field.to_python(("a", "b")) == ("a", "b")

    def test_single_item_list(self):
        field = make_field()
        assert field.to_python(["solo"]) == ["solo"]


# ===========================================================================
# to_python — comma-separated string parsing (basic)
# ===========================================================================


class TestToPythonStringParsing:
    def test_simple_comma_separated(self):
        field = make_field()
        assert field.to_python("a,b,c") == ["a", "b", "c"]

    def test_whitespace_is_stripped(self):
        field = make_field()
        assert field.to_python("a, b, c") == ["a", "b", "c"]

    def test_leading_trailing_whitespace(self):
        field = make_field()
        assert field.to_python("  a ,  b ,  c  ") == ["a", "b", "c"]

    def test_empty_segments_are_filtered(self):
        field = make_field()
        assert field.to_python("a,,b") == ["a", "b"]

    def test_all_empty_commas(self):
        field = make_field()
        assert field.to_python(",,") == []

    def test_mixed_empty_segments(self):
        field = make_field()
        assert field.to_python(",a, ,b,") == ["a", "b"]

    def test_single_item_no_comma(self):
        field = make_field()
        assert field.to_python("hello") == ["hello"]

    def test_single_item_with_spaces(self):
        field = make_field()
        assert field.to_python("  hello  ") == ["hello"]

    def test_empty_string(self):
        field = make_field()
        assert field.to_python("") == []

    def test_only_spaces(self):
        field = make_field()
        assert field.to_python("   ") == []

    def test_repeated_values_preserved(self):
        field = make_field()
        assert field.to_python("a,a,b") == ["a", "a", "b"]


# ===========================================================================
# to_python — quoted values with embedded commas
# ===========================================================================


class TestToPythonQuotedValues:
    """Values wrapped in double quotes may contain commas without splitting."""

    def test_double_quoted_with_embedded_comma(self):
        field = make_field()
        assert field.to_python('paris,"quoted, with commas",tokyo') == [
            "paris",
            "quoted, with commas",
            "tokyo",
        ]

    def test_quoted_at_start(self):
        field = make_field()
        assert field.to_python('"hello, world",tokyo') == [
            "hello, world",
            "tokyo",
        ]

    def test_quoted_with_trailing_space(self):
        field = make_field()
        assert field.to_python('"hello, world" , tokyo') == [
            "hello, world",
            "tokyo",
        ]

    def test_escaped_quotes_inside_quoted_field(self):
        field = make_field()
        assert field.to_python('"say ""hi"""') == ['say "hi"']

    def test_mixed_quoted_and_unquoted(self):
        field = make_field()
        assert field.to_python('a,"b, c",d') == ["a", "b, c", "d"]

    def test_multiple_quoted_fields(self):
        field = make_field()
        assert field.to_python('"x, y","z, w"') == ["x, y", "z, w"]

    def test_unbalanced_quote_degrades_gracefully(self):
        """An unbalanced opening quote does not crash; it is treated
        roughly like a normal split (the quote is preserved in the item)."""
        field = make_field()
        result = field.to_python('paris, "unclosed, tokyo')
        # csv does not treat the spaced quote as a delimiter-escape,
        # so the comma still splits — but no exception is raised
        assert len(result) == 3

    def test_stray_quote_mid_field(self):
        field = make_field()
        result = field.to_python('a, unquoted" mid, b')
        assert result == ["a", 'unquoted" mid', "b"]


# ===========================================================================
# to_python — non-string, non-list fallback
# ===========================================================================


class TestToPythonFallback:
    def test_integer_returns_as_is(self):
        field = CommaSeparatedArrayField(models.IntegerField())
        assert field.to_python(42) == 42

    def test_none_via_super(self):
        field = make_field()
        assert field.to_python(None) is None


# ===========================================================================
# Round-trip: to_python on various inputs
# ===========================================================================


class TestRoundTrip:
    def test_string_in_list_out(self):
        field = make_field()
        assert field.to_python("paris,paris9,Paris") == ["paris", "paris9", "Paris"]

    def test_list_in_list_out_unchanged(self):
        field = make_field()
        assert field.to_python(["x", "y"]) == ["x", "y"]

    def test_none_round_trip(self):
        field = make_field()
        assert field.to_python(None) is None


# ===========================================================================
# get_prep_value — the save() path
# ===========================================================================


class TestGetDbPrepSave:
    """get_db_prep_save() is the method called during save() and must
    produce a list so PostgreSQL receives a valid array literal."""

    def _prep(self, field, value):
        return field.get_db_prep_save(value, connection=None)

    def test_string_is_parsed_to_list(self):
        field = make_field()
        assert self._prep(field, "a,b,c") == ["a", "b", "c"]

    def test_string_with_spaces(self):
        field = make_field()
        assert self._prep(field, "a, b, c") == ["a", "b", "c"]

    def test_quoted_with_embedded_comma(self):
        field = make_field()
        result = self._prep(field, 'paris,"quoted, with commas",tokyo')
        assert result == ["paris", "quoted, with commas", "tokyo"]

    def test_list_passthrough(self):
        field = make_field()
        assert self._prep(field, ["a", "b"]) == ["a", "b"]

    def test_tuple_passthrough(self):
        field = make_field()
        result = self._prep(field, ("a", "b"))
        assert list(result) == ["a", "b"]

    def test_none_passthrough(self):
        field = make_field()
        assert self._prep(field, None) is None

    def test_empty_string(self):
        field = make_field()
        assert self._prep(field, "") == []

    def test_integer_passthrough(self):
        field = CommaSeparatedArrayField(models.IntegerField())
        assert self._prep(field, 42) == 42


# ===========================================================================
# pre_save — normalizes the model attribute
# ===========================================================================


class TestPreSave:
    """pre_save() is called by the SQL compiler before get_db_prep_save.
    It should parse strings and write the result back to the model instance."""

    def _make_instance(self, value):
        from examples.models import GeoName

        obj = GeoName(
            geonameid=99,
            name="Test",
            asciiname="Test",
            alternatenames=value,
            latitude="0",
            longitude="0",
            feature_class="A",
            feature_code="PPL",
            modification_date="2026-01-01",
        )
        return obj

    def test_string_is_parsed_and_set_on_instance(self):
        from examples.models import GeoName

        field = GeoName._meta.get_field("alternatenames")
        obj = self._make_instance("a, b, c")
        result = field.pre_save(obj, add=True)
        assert result == ["a", "b", "c"]
        assert obj.alternatenames == ["a", "b", "c"]

    def test_quoted_string_is_parsed(self):
        from examples.models import GeoName

        field = GeoName._meta.get_field("alternatenames")
        obj = self._make_instance('x,"y, z",w')
        result = field.pre_save(obj, add=True)
        assert result == ["x", "y, z", "w"]
        assert obj.alternatenames == ["x", "y, z", "w"]

    def test_list_is_unchanged(self):
        from examples.models import GeoName

        field = GeoName._meta.get_field("alternatenames")
        obj = self._make_instance(["a", "b"])
        result = field.pre_save(obj, add=True)
        assert result == ["a", "b"]
        assert obj.alternatenames == ["a", "b"]

    def test_none_is_unchanged(self):
        from examples.models import GeoName

        field = GeoName._meta.get_field("alternatenames")
        obj = self._make_instance(None)
        result = field.pre_save(obj, add=True)
        assert result is None
        assert obj.alternatenames is None


# ===========================================================================
# formfield() — returns CommaSeparatedArrayFormField
# ===========================================================================


class TestFormField:
    def test_formfield_returns_custom_class(self):
        field = make_field()
        ff = field.formfield()
        assert isinstance(ff, CommaSeparatedArrayFormField)

    def test_formfield_is_simple_array_field_subclass(self):
        from django.contrib.postgres.forms import SimpleArrayField

        field = make_field()
        ff = field.formfield()
        assert isinstance(ff, SimpleArrayField)

    def test_formfield_widget_is_text_input(self):
        field = make_field()
        ff = field.formfield()
        assert isinstance(ff.widget, forms.TextInput)

    def test_explicit_form_class_is_respected(self):
        """If the caller passes their own form_class, it wins over our default."""

        class MyCustomField(CommaSeparatedArrayFormField):
            pass

        field = make_field()
        ff = field.formfield(form_class=MyCustomField)
        assert type(ff) is MyCustomField


# ===========================================================================
# CommaSeparatedArrayFormField — to_python
# ===========================================================================


class TestFormFieldToPython:
    def test_simple_comma_separated(self):
        ff = make_form_field()
        assert ff.to_python("a,b,c") == ["a", "b", "c"]

    def test_whitespace_stripped(self):
        ff = make_form_field()
        assert ff.to_python("a, b, c") == ["a", "b", "c"]

    def test_empty_segments_filtered(self):
        ff = make_form_field()
        assert ff.to_python("a,,b") == ["a", "b"]

    def test_empty_string(self):
        ff = make_form_field()
        assert ff.to_python("") == []

    def test_quoted_with_embedded_comma(self):
        ff = make_form_field()
        assert ff.to_python('paris,"quoted, with commas",tokyo') == [
            "paris",
            "quoted, with commas",
            "tokyo",
        ]

    def test_list_passthrough(self):
        ff = make_form_field()
        assert ff.to_python(["a", "b"]) == ["a", "b"]

    def test_single_item(self):
        ff = make_form_field()
        assert ff.to_python("hello") == ["hello"]


# ===========================================================================
# CommaSeparatedArrayFormField — prepare_value (display / HTML value)
# ===========================================================================


class TestFormFieldPrepareValue:
    def test_simple_list(self):
        ff = make_form_field()
        assert ff.prepare_value(["a", "b", "c"]) == "a,b,c"

    def test_empty_list(self):
        ff = make_form_field()
        assert ff.prepare_value([]) == ""

    def test_none(self):
        ff = make_form_field()
        assert ff.prepare_value(None) is None

    def test_item_with_comma_is_quoted(self):
        ff = make_form_field()
        result = ff.prepare_value(["paris", "quoted, with commas", "tokyo"])
        assert result == 'paris,"quoted, with commas",tokyo'

    def test_item_with_quote_is_escaped(self):
        ff = make_form_field()
        result = ff.prepare_value(['say "hi"'])
        # No comma, so no quoting needed; the existing quote is in the value
        assert result == 'say "hi"'

    def test_item_with_comma_and_quotes(self):
        ff = make_form_field()
        result = ff.prepare_value(['say "hi", ok'])
        assert result == '"say ""hi"", ok"'


# ===========================================================================
# CommaSeparatedArrayFormField — round-trip (prepare_value → to_python)
# ===========================================================================


class TestFormFieldRoundTrip:
    def test_simple_values(self):
        ff = make_form_field()
        original = ["ayy", "bee", "cee", "dee"]
        assert ff.to_python(ff.prepare_value(original)) == original

    def test_values_with_embedded_commas(self):
        ff = make_form_field()
        original = ["paris", "quoted, with commas", "tokyo"]
        html = ff.prepare_value(original)
        assert html == 'paris,"quoted, with commas",tokyo'
        assert ff.to_python(html) == original

    def test_values_with_quotes_and_commas(self):
        ff = make_form_field()
        original = ['say "hi", ok', "berlin"]
        html = ff.prepare_value(original)
        assert ff.to_python(html) == original

    def test_single_value(self):
        ff = make_form_field()
        assert ff.to_python(ff.prepare_value(["solo"])) == ["solo"]

    def test_empty_list_round_trip(self):
        ff = make_form_field()
        assert ff.to_python(ff.prepare_value([])) == []


# ===========================================================================
# CommaSeparatedArrayFormField — clean (full form validation)
# ===========================================================================


class TestFormFieldClean:
    def test_clean_simple(self):
        ff = make_form_field()
        assert ff.clean("a, b, c") == ["a", "b", "c"]

    def test_clean_quoted(self):
        ff = make_form_field()
        assert ff.clean('x,"y, z",w') == ["x", "y, z", "w"]

    def test_clean_with_max_length_exceeded(self):
        ff = CommaSeparatedArrayFormField(
            base_field=forms.CharField(max_length=5), max_length=2
        )
        with pytest.raises(ValidationError):
            ff.clean("aaaaaa,bb")  # "aaaaaa" exceeds max_length=5

    def test_clean_with_item_count_exceeded(self):
        ff = CommaSeparatedArrayFormField(
            base_field=forms.CharField(max_length=50), max_length=2
        )
        with pytest.raises(ValidationError):
            ff.clean("a,b,c")  # 3 items exceeds max_length=2

    def test_to_python_base_field_validation_error(self):
        """When the base field's to_python fails, the error is collected
        and raised with an item index prefix."""
        ff = CommaSeparatedArrayFormField(base_field=forms.IntegerField())
        with pytest.raises(ValidationError) as exc_info:
            ff.to_python("a, 1, b")
        # Two items ("a" and "b") fail IntegerField.to_python
        assert len(exc_info.value.error_list) == 2
        assert "Item 1" in str(exc_info.value)
        assert "Item 3" in str(exc_info.value)


# ===========================================================================
# Integration with a real model (requires a PostgreSQL database)
# ===========================================================================


_requires_db = pytest.mark.skipif(
    not os.environ.get("DB_DATABASE"),
    reason="requires a PostgreSQL database (set DB_DATABASE, DB_USERNAME, DB_PASSWORD)",
)


@_requires_db
@pytest.mark.django_db
class TestModelIntegration:
    def test_create_with_comma_string(self):
        from examples.models import GeoName

        obj = GeoName.objects.create(
            geonameid=1,
            name="Paris",
            asciiname="Paris",
            alternatenames="Paris,Paris9,Paris XI, Paris XII",
            latitude="48.8",
            longitude="2.3",
            feature_class="A",
            feature_code="PPL",
            modification_date="2026-01-01",
        )
        assert obj.alternatenames == ["Paris", "Paris9", "Paris XI", "Paris XII"]

    def test_create_with_list(self):
        from examples.models import GeoName

        obj = GeoName.objects.create(
            geonameid=2,
            name="London",
            asciiname="London",
            alternatenames=["London", "Lundin"],
            latitude="51.5",
            longitude="-0.1",
            feature_class="A",
            feature_code="PPL",
            modification_date="2026-01-01",
        )
        assert obj.alternatenames == ["London", "Lundin"]

    def test_create_with_quoted_comma_string(self):
        from examples.models import GeoName

        obj = GeoName.objects.create(
            geonameid=5,
            name="Quoted",
            asciiname="Quoted",
            alternatenames='Paris,"Paris, XI",Paris9',
            latitude="48.8",
            longitude="2.3",
            feature_class="A",
            feature_code="PPL",
            modification_date="2026-01-01",
        )
        assert obj.alternatenames == ["Paris", "Paris, XI", "Paris9"]

    def test_default_is_empty_list(self):
        from examples.models import GeoName

        obj = GeoName(
            geonameid=3,
            name="Test",
            asciiname="Test",
            latitude="0",
            longitude="0",
            feature_class="A",
            feature_code="PPL",
            modification_date="2026-01-01",
        )
        assert obj.alternatenames == []

    def test_none_alternatenames(self):
        from examples.models import GeoName

        obj = GeoName(
            geonameid=4,
            name="Null",
            asciiname="Null",
            alternatenames=None,
            latitude="0",
            longitude="0",
            feature_class="A",
            feature_code="PPL",
            modification_date="2026-01-01",
        )
        assert obj.alternatenames is None

    def test_admin_form_uses_custom_form_field(self):
        from django.forms import models as form_models
        from examples.models import GeoName

        form_class = form_models.modelform_factory(GeoName, fields=["geonameid", "alternatenames"])
        form = form_class()
        ff = form.fields["alternatenames"]
        assert isinstance(ff, CommaSeparatedArrayFormField)
