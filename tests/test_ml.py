import numpy as np
import pandas as pd

from outturn.matching import block, pairs, report, select, sweep
from outturn.train import split


def test_block_and_identity_invariance():
    frame = pd.DataFrame(dict(expected=np.arange(100), paid=np.arange(100), id=np.arange(100)))
    x, y, _, _ = pairs(frame)
    assert y[:, 0].all()
    frame.id = frame.id[::-1].to_numpy()
    assert np.array_equal(x, pairs(frame)[0])
    paid = np.array([8, 1, 3, 6, 7, 10, 11, 2, 2, 9])
    assert set(block(np.array([2]), paid, 2)[0]) == {7, 8}


def test_no_customer_overlap():
    frame = pd.DataFrame(dict(customer_unique_id=np.repeat(np.arange(100), 3)))
    a, b, c = (set(f.customer_unique_id) for f in split(frame))
    assert not (a & b or b & c or a & c)


def test_abstention():
    scores = np.array([[1.0, 1.0], [0.9, 0.1], [0.2, 0.5]])
    y = np.array([[True, False], [True, False], [True, False]])
    threshold = select(sweep(scores, y))
    stats = report(scores, y, threshold)
    assert stats["correct"] == 1 and stats["abstained"] == 2 and stats["wrong"] == 0
    assert select(sweep(scores, ~y & False)) is None
