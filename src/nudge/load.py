"""Download the X5 RetailHero CSVs and load them into DuckDB's `raw` schema."""

from __future__ import annotations

from pathlib import Path

import requests

from nudge.config import load_config, repo_path
from nudge.db import connect


def download_file(url: str, dest: Path, expected_size: int) -> Path:
    """Stream `url` to `dest`; skip if already present with the exact size."""
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size == expected_size:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    try:
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(part, "wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 20):
                    f.write(chunk)
        size = part.stat().st_size
        if size != expected_size:
            raise ValueError(f"{url}: got {size} bytes, expected {expected_size}")
        part.replace(dest)
    finally:
        if part.exists():
            part.unlink()
    return dest


def load_raw(con, raw_dir: Path, names: list[str]) -> dict[str, int]:
    """Create raw.<name> from <raw_dir>/<name>.csv.gz for each name; return row counts."""
    con.execute("create schema if not exists raw")
    counts = {}
    for name in names:
        path = (Path(raw_dir) / f"{name}.csv.gz").as_posix()
        con.execute(
            f"create or replace table raw.{name} as "
            f"select * from read_csv('{path}', header = true, sample_size = 200000)"
        )
        counts[name] = con.execute(f"select count(*) from raw.{name}").fetchone()[0]
    return counts


def main() -> None:
    cfg = load_config()
    raw_dir = repo_path(cfg["paths"]["raw_dir"])
    files: dict[str, int] = cfg["source"]["files"]
    for name, size in files.items():
        url = f"{cfg['source']['base_url']}/{name}.csv.gz"
        print(f"download {name} ...", flush=True)
        download_file(url, raw_dir / f"{name}.csv.gz", size)
    with connect() as con:
        counts = load_raw(con, raw_dir, list(files))
        print("row counts:", counts)
        print("purchases date range:",
              con.execute("select min(transaction_datetime), max(transaction_datetime) from raw.purchases").fetchone())
        print("products columns:", [r[0] for r in con.execute("describe raw.products").fetchall()])
        print("purchases columns:", con.execute("describe raw.purchases").fetchall())


if __name__ == "__main__":
    main()
