"""Text helpers for official Korean documents covering amounts in words, weekdays, age, and changes.

Independently implemented from examples of how official Korean documents write these values.
Run the assertion-based self-tests with python korean_doc_text.py
"""
import sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

_DIGITS = "영일이삼사오육칠팔구"
_SMALL = ["", "십", "백", "천"]
_BIG = ["", "만", "억", "조", "경"]
_WEEK = "월화수목금토일"


def won_korean(n: int) -> str:
    """Format a won amount in figures and in Korean numerals, e.g. 12340 -> "KRW 12,340 (in words)". Keeps the leading one-digit before ten, hundred and thousand, as official documents do. Exact output: see the self-test."""
    if not isinstance(n, int) or n < 0:
        raise ValueError(f"Expected a nonnegative integer: {n!r}")
    if n == 0:
        return "금0원(금영원)"
    parts, g, rest = [], 0, n
    while rest:
        rest, chunk = divmod(rest, 10000)
        if chunk:
            s = "".join(_DIGITS[int(c)] + _SMALL[3 - i] for i, c in enumerate(f"{chunk:04d}") if c != "0")
            parts.append(s + _BIG[g])
        g += 1
        if g >= len(_BIG) and rest:
            raise ValueError(f"Amount exceeds the supported range (below 10^20): {n}")
    return f"금{n:,}원(금{''.join(reversed(parts))}원)"


def _parse_ymd(s: str) -> date:
    s = s.strip()
    if len(s) != 8 or not s.isdigit():
        raise ValueError(f"Expected exactly eight digits in YYYYMMDD format: {s!r}")
    return date(int(s[:4]), int(s[4:6]), int(s[6:]))


def date_kr(s: str) -> str:
    """Format YYYYMMDD as "YYYY. M. D.(weekday)" with the Korean weekday initial. Exact output: see the self-test."""
    d = _parse_ymd(s)
    return f"{d.year}. {d.month}. {d.day}.({_WEEK[d.weekday()]})"


def man_age(birth: str, today: date | None = None) -> str:
    """'930705' or '19930705' -> '930705(33)'. For six-digit dates, assume the 1900s if the two-digit year exceeds the last two digits of the reference year."""
    today = today or date.today()
    b = birth.strip()
    if len(b) == 6 and b.isdigit():
        century = 1900 if int(b[:2]) > today.year % 100 else 2000
        d = _parse_ymd(f"{century + int(b[:2])}{b[2:]}")
    else:
        d = _parse_ymd(b)
    age = today.year - d.year - ((today.month, today.day) < (d.month, d.day))
    if age < 0:
        raise ValueError(f"Birth date is later than the reference date: {birth!r}")
    return f"{b}({age})"


def _round(x: Decimal, places: int) -> Decimal:
    return x.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def change_phrase(old, new, unit: str = "", places: int = 0) -> str:
    """Describe a change from *old* to *new* as "rate% increase/decrease (amount unit, arrow)" in Korean. *places* sets the decimal places of the rate. Exact output: see the self-test."""
    old, new = Decimal(str(old)), Decimal(str(new))
    if old == 0:
        raise ValueError("Cannot calculate percentage change from a zero baseline")
    diff = new - old
    if diff == 0:
        return "변동 없음"
    rate = _round(abs(diff) / abs(old) * 100, places)
    word, arrow = ("증가", "↑") if diff > 0 else ("감소", "↓")
    amt = abs(diff).normalize()
    return f"{rate}% {word}({amt:f}{unit}{arrow})"


def pp_phrase(old_pct, new_pct, places: int = 1) -> str:
    """Describe the difference between two percentages in percentage points (%p) in Korean, with both values. Exact output: see the self-test."""
    old, new = Decimal(str(old_pct)), Decimal(str(new_pct))
    diff = new - old
    if diff == 0:
        return "변동 없음"
    word = "증가" if diff > 0 else "감소"
    return f"{_round(abs(diff), places)}%p {word}({_round(old, places)}%→{_round(new, places)}%)"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    # Examples of how official Korean documents write these values
    assert won_korean(12340) == "금12,340원(금일만이천삼백사십원)"
    assert won_korean(1234567890) == "금1,234,567,890원(금일십이억삼천사백오십육만칠천팔백구십원)"
    assert date_kr("20260101") == "2026. 1. 1.(목)"
    assert change_phrase(30, 40, "명") == "33% 증가(10명↑)"
    # Boundary cases and counterexamples
    assert won_korean(0) == "금0원(금영원)"
    assert won_korean(100000000) == "금100,000,000원(금일억원)"
    assert won_korean(10010) == "금10,010원(금일만일십원)"
    assert man_age("930705", date(2026, 12, 7)) == "930705(33)"
    assert man_age("930705", date(2026, 7, 4)) == "930705(32)"  # Day before the birthday
    assert man_age("050101", date(2026, 12, 7)) == "050101(21)"  # Birth year in the 2000s
    assert man_age("20000229", date(2026, 2, 28)) == "20000229(25)"
    assert change_phrase(40, 30, "명") == "25% 감소(10명↓)"
    assert change_phrase(3, 4, "건", places=1) == "33.3% 증가(1건↑)"
    assert change_phrase(8, 9) == "13% 증가(1↑)"  # 12.5 rounds up to 13 using half-up rounding instead of banker's rounding
    assert change_phrase(5, 5) == "변동 없음"
    assert pp_phrase(10, 12.5) == "2.5%p 증가(10.0%→12.5%)"
    assert pp_phrase(33.3, 30) == "3.3%p 감소(33.3%→30.0%)"
    for bad in (lambda: won_korean(-1), lambda: date_kr("2026011"), lambda: change_phrase(0, 1),
                lambda: man_age("20300101", date(2026, 1, 1))):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("Expected ValueError was not raised")
    print("korean_doc_text self-test OK")
