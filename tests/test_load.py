import pytest

from nudge.db import connect
from nudge.load import download_file


class _FakeResponse:
    def __init__(self, chunks):
        self._chunks = chunks

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size=1):
        yield from self._chunks

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_download_skips_when_present_with_right_size(tmp_path, monkeypatch):
    f = tmp_path / "x.csv.gz"
    f.write_bytes(b"12345")
    monkeypatch.setattr("nudge.load.requests.get", lambda *a, **k: pytest.fail("network called"))
    assert download_file("http://unused", f, expected_size=5) == f


def test_download_rejects_wrong_size(tmp_path, monkeypatch):
    monkeypatch.setattr("nudge.load.requests.get", lambda *a, **k: _FakeResponse([b"abc"]))
    with pytest.raises(ValueError):
        download_file("http://x", tmp_path / "y.csv.gz", expected_size=5)
    assert not (tmp_path / "y.csv.gz").exists()
    assert not (tmp_path / "y.csv.gz.part").exists()


def test_download_writes_file_of_expected_size(tmp_path, monkeypatch):
    monkeypatch.setattr("nudge.load.requests.get", lambda *a, **k: _FakeResponse([b"ab", b"cde"]))
    out = download_file("http://x", tmp_path / "z.csv.gz", expected_size=5)
    assert out.read_bytes() == b"abcde"


@pytest.mark.data
def test_raw_row_counts():
    con = connect(read_only=True)
    counts = {
        t: con.execute(f"select count(*) from raw.{t}").fetchone()[0]
        for t in ["clients", "uplift_train", "purchases"]
    }
    assert counts == {"clients": 400162, "uplift_train": 200039, "purchases": 45786568}
