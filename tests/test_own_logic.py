import pytest

from app.core.pagination import Pagination, build_query, percent_encode
from app.core.rate_limit import SlidingWindowLimiter, first_fresh_index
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


@pytest.mark.parametrize(
    ("attempts", "border", "expected"),
    [
        ([], 5, 0),
        ([1, 2, 3], 0, 0),
        ([1, 2, 3], 2, 2),
        ([1, 2, 3], 3, 3),
        ([1, 2, 3], 9, 3),
    ],
)
def test_first_fresh_index(attempts, border, expected):
    assert first_fresh_index(attempts, border) == expected


def test_limiter_blocks_and_unblocks_by_time():
    limiter = SlidingWindowLimiter(max_attempts=3, window_seconds=60)
    for moment in (0, 10, 20):
        assert limiter.retry_after("a", now=moment) == 0
        limiter.hit("a", now=moment)
    assert limiter.retry_after("a", now=30) == 30
    assert limiter.retry_after("a", now=59.5) == 1
    assert limiter.retry_after("a", now=60) == 0
    assert limiter.retry_after("b", now=30) == 0


def test_limiter_reset_and_cleanup():
    limiter = SlidingWindowLimiter(max_attempts=1, window_seconds=10)
    limiter.hit("a", now=0)
    limiter.reset("a")
    assert limiter.retry_after("a", now=1) == 0
    limiter.hit("old", now=0)
    assert limiter.retry_after("old", now=100) == 0
    assert "old" not in limiter.attempts


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("abc-_.~09", "abc-_.~09"),
        ("a b", "a%20b"),
        ("50%&", "50%25%26"),
        ("я", "%D1%8F"),
    ],
)
def test_percent_encode(text, expected):
    assert percent_encode(text) == expected


def test_build_query():
    params = [("search", "python developer"), ("limit", "2")]
    assert build_query(params) == "search=python%20developer&limit=2"


def test_pagination_object():
    page = Pagination(10, 20)
    assert (page.limit, page.offset) == (10, 20)
    assert repr(page) == "Pagination(limit=10, offset=20)"
