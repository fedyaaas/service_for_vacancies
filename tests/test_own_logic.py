import pytest

from app.schemas.validators import (
    check_password_strength,
    clean_cover_letter,
    collapse_spaces,
    normalize_full_name,
)
from app.services.notification import format_sse
from app.services.stats import top_k
from app.services.vacancy import escape_like, split_search


def test_top_k_orders_by_count_then_id():
    counts = {5: 1, 2: 3, 9: 3, 1: 2, 7: 1}
    assert top_k(counts, 3) == [(2, 3), (9, 3), (1, 2)]


def test_top_k_with_fewer_items_than_k():
    assert top_k({4: 2, 3: 5}, 5) == [(3, 5), (4, 2)]


def test_top_k_empty():
    assert top_k({}, 5) == []


def test_top_k_matches_full_sort():
    counts = {number: (number * 7) % 11 for number in range(1, 60)}
    expected = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:5]
    assert top_k(counts, 5) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("50%", "50\\%"),
        ("a_b", "a\\_b"),
        ("c:\\dir", "c:\\\\dir"),
        ("обычный", "обычный"),
    ],
)
def test_escape_like(text, expected):
    assert escape_like(text) == expected


def test_split_search_removes_repeats_and_limits():
    assert split_search("Python  python SQL") == ["Python", "SQL"]
    assert split_search("a b c d e f g") == ["a", "b", "c", "d", "e"]
    assert split_search("   ") == []


def test_format_sse_splits_lines():
    assert format_sse("one\ntwo", 3) == "id: 3\ndata: one\ndata: two\n\n"
    assert format_sse("text") == "data: text\n\n"


def test_collapse_spaces():
    assert collapse_spaces("  a \t b\n c ") == "a b c"
    with pytest.raises(ValueError):
        collapse_spaces(" \n ")


@pytest.mark.parametrize("password", ["password123", "Пароль2026"])
def test_strong_password(password):
    assert check_password_strength(password) == password


@pytest.mark.parametrize("password", ["12345678", "onlyletters", "pass 1234"])
def test_weak_password(password):
    with pytest.raises(ValueError):
        check_password_strength(password)


def test_normalize_full_name():
    assert normalize_full_name(" анна  мария-луиза ") == "Анна Мария-Луиза"
    assert normalize_full_name("д'Артаньян") == "Д'Артаньян"
    with pytest.raises(ValueError):
        normalize_full_name("Иван 3")


def test_clean_cover_letter():
    assert clean_cover_letter("  a \n\n\n b \n") == "a\n\nb"
    assert clean_cover_letter("\n\n a") == "a"
    assert clean_cover_letter("   ") is None
    assert clean_cover_letter(None) is None
