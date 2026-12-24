import pytest

from outturn.evidence import summary
from outturn.retrieval import DOCS


@pytest.mark.parametrize(
    ("gap", "key", "text"),
    [(105, "units", "above"), (-105, "partial", "below"), (None, "lines", "Insufficient")],
)
def test_signed_evidence(gap, key, text):
    data = {
        "record": {"delta": gap, "reason": "Missing items" if gap is None else "Amount mismatch"},
        "anomaly": None,
        "candidates": [],
    }
    report = summary(data)
    assert report["docs"][0]["key"] == key
    assert text in report["facts"]["amount"]
    assert report["docs"][0]["url"] in {row[2] for row in DOCS}


def test_color_contrast():
    def luminance(code):
        channels = [int(code[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        return sum(
            weight * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
            for weight, v in zip((0.2126, 0.7152, 0.0722), channels, strict=True)
        )

    for fg, bg in [
        ("2457d6", "ffffff"),
        ("60646e", "ffffff"),
        ("087451", "e9f7ef"),
        ("925400", "fff6df"),
        ("ba2936", "fff0f0"),
        ("18181b", "ffffff"),
    ]:
        assert (luminance(bg) + 0.05) / (luminance(fg) + 0.05) >= 4.5
