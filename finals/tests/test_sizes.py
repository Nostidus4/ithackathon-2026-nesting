import itertools, json, pathlib, random
import pytest
from server.sizes import MAX_SIZES, SizeError, size_key, size_name, sort_sizes, unify

C = json.loads((pathlib.Path(__file__).parent / "size_cases.json").read_text(encoding="utf8"))


@pytest.mark.parametrize("g", C["same"])
def test_spellings_of_one_size(g):
    assert len({size_key(x) for x in g}) == 1, [size_key(x) for x in g]


@pytest.mark.parametrize("a,b", C["different"])
def test_different_sizes(a, b):
    assert size_key(a) != size_key(b)


@pytest.mark.parametrize("g", C["sorted"])
def test_order_of_sizes(g):
    h = g[:]
    random.Random(1).shuffle(h)
    assert sort_sizes(h) == g


@pytest.mark.parametrize("x", C["bad"])
def test_bad_names(x):
    with pytest.raises(SizeError):
        size_name(x)


def test_pieces_take_the_name_of_the_order():
    r = unify(
        {"W": 1, "order": {"42": 5, "41": 3}, "pieces": [{"id": "A", "size": 41}, {"id": "A", "size": "Size 42"}]}
    )
    assert list(r["order"].items()) == [("41", 3), ("42", 5)] and [p["size"] for p in r["pieces"]] == ["41", "42"]


def test_one_size_written_twice_in_the_order():
    with pytest.raises(SizeError, match="cùng một cỡ"):
        unify({"order": {"XXL": 1, "2XL": 2}, "pieces": []})


def test_too_many_sizes():
    with pytest.raises(SizeError):
        unify({"order": {str(i): 1 for i in range(30, 31 + MAX_SIZES)}, "pieces": []})


def test_unify_twice_changes_nothing():
    r = unify({"order": {"m": 1, "Size L": 2}, "pieces": [{"size": "M"}, {"size": "l"}]})
    assert unify(r) == r
