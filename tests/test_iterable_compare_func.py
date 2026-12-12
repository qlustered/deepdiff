"""Tests for how ``iterable_compare_func`` pairs items in lists (#307).

An item the compare function rejects is reported as removed and added, even when the
removed and added items sit at the same index. That pair used to be rewritten into a
single ``values_changed``, which discarded the compare function's answer.
"""
import pytest

from deepdiff import DeepDiff, Delta
from deepdiff.helper import CannotCompare, TREE_VIEW


def by_id(x, y, level=None):
    try:
        return x["id"] == y["id"]
    except Exception:
        raise CannotCompare() from None


def by_uuid(x, y, level=None):
    try:
        return x["uuid"] == y["uuid"]
    except Exception:
        raise CannotCompare() from None


class TestUnmatchedItems:
    @pytest.mark.parametrize("t1, t2, kwargs, expected", [
        ([{"id": 1}, {"id": 2}], [{"id": 1}, {"id": 3}],
         {}, {"iterable_item_added": {"root[1]": {"id": 3}},
              "iterable_item_removed": {"root[1]": {"id": 2}}}),
        ({"a": [{"id": 1}, {"id": 2}]}, {"a": [{"id": 1}, {"id": 3}]},
         {}, {"iterable_item_added": {"root['a'][1]": {"id": 3}},
              "iterable_item_removed": {"root['a'][1]": {"id": 2}}}),
        ([{"id": 1}], [{"id": 2}],
         {}, {"iterable_item_added": {"root[0]": {"id": 2}},
              "iterable_item_removed": {"root[0]": {"id": 1}}}),
        ([{"id": 1}, {"id": 2}], [{"id": 1}, {"id": 3}],
         {"ignore_order": True}, {"iterable_item_added": {"root[1]": {"id": 3}},
                                  "iterable_item_removed": {"root[1]": {"id": 2}}}),
        ({"a": [{"id": 1}, {"id": 2}]}, {"a": [{"id": 1}, {"id": 3}]},
         {"ignore_order": True}, {"iterable_item_added": {"root['a'][1]": {"id": 3}},
                                  "iterable_item_removed": {"root['a'][1]": {"id": 2}}}),
    ])
    def test_unmatched_items_are_added_and_removed(self, t1, t2, kwargs, expected):
        assert DeepDiff(t1, t2, iterable_compare_func=by_id, **kwargs) == expected
        tree = DeepDiff(t1, t2, iterable_compare_func=by_id, view=TREE_VIEW, **kwargs)
        for report_type, paths in expected.items():
            assert {level.path() for level in tree[report_type]} == set(paths)

    def test_delta_round_trip(self):
        t1 = [{"id": 1}, {"id": 2}]
        t2 = [{"id": 1}, {"id": 3}]
        assert t1 + Delta(DeepDiff(t1, t2, iterable_compare_func=by_id)) == t2

    def test_matched_items_are_still_diffed_deeper(self):
        t1 = [{"id": 1, "v": 1}]
        t2 = [{"id": 1, "v": 2}]
        assert DeepDiff(t1, t2, iterable_compare_func=by_id) == {
            "values_changed": {"root[0]['v']": {"new_value": 2, "old_value": 1}}}

    def test_issue_307_nested_list_of_records(self):
        t1 = {"numberfield_set": [{"uuid": "a", "name": "field_1"},
                                  {"uuid": "b", "name": "field_2"}],
              "version": "0.0.0"}
        t2 = {"numberfield_set": [{"uuid": "a", "name": "field_1"},
                                  {"uuid": "c", "name": "field_3"}],
              "version": "0.0.1"}
        assert DeepDiff(t1, t2, iterable_compare_func=by_uuid, ignore_order=True) == {
            "values_changed": {"root['version']": {"new_value": "0.0.1", "old_value": "0.0.0"}},
            "iterable_item_added": {"root['numberfield_set'][1]": {"uuid": "c", "name": "field_3"}},
            "iterable_item_removed": {"root['numberfield_set'][1]": {"uuid": "b", "name": "field_2"}},
        }
