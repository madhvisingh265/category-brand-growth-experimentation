"""
Fetch The Complete Journey tables and cache them as parquet.

    python -m src.download_data

Source: the `completejourney` data package, which mirrors 84.51's Complete
Journey study under a CC0 public-domain dedication. The raw tables are NOT
committed to this repository (the promotions table alone is ~21M rows), so
this script is the reproducible entry point.

Every table is checked against the published row count in src/config.py and a
SHA-256 is recorded per file in data/raw/PROVENANCE.json, so nobody has to
trust that these are the real tables - they can verify.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone

from src import config


def sha256_of(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch() -> dict:
    try:
        import completejourney_py as cj
    except ImportError:
        print(
            "ERROR: completejourney-py is not installed.\n"
            "       pip install completejourney-py\n"
            "       (or pip install -r requirements.txt)",
            file=sys.stderr,
        )
        raise
    print("[download] fetching Complete Journey tables ...")
    return cj.get_data()


def main() -> int:
    config.DATA_RAW.mkdir(parents=True, exist_ok=True)
    data = fetch()

    missing = [t for t in config.RAW_TABLES if t not in data]
    if missing:
        print(f"ERROR: source did not return expected tables: {missing}", file=sys.stderr)
        return 1

    provenance = {
        "fetched_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": config.DATASET_NAME,
        "citation": config.DATASET_CITATION,
        "licence": config.DATASET_LICENCE,
        "source_url": config.DATASET_URL,
        "tables": {},
    }

    ok = True
    for name in config.RAW_TABLES:
        df = data[name]
        path = config.DATA_RAW / f"{name}.parquet"
        df.to_parquet(path, index=False)

        expected = config.EXPECTED_ROWS.get(name)
        matches = expected is None or len(df) == expected
        ok = ok and matches
        provenance["tables"][name] = {
            "rows": int(len(df)),
            "expected_rows": expected,
            "rows_match_published": bool(matches),
            "columns": list(df.columns),
            "bytes": path.stat().st_size,
            "sha256": sha256_of(path),
        }
        flag = "ok" if matches else "ROW COUNT MISMATCH"
        print(f"[download]   {name:24s} {len(df):>10,} rows  [{flag}]")

    # Household count is the denominator for every penetration metric, so it is
    # verified explicitly rather than inferred.
    hh = int(data["transactions"]["household_id"].nunique())
    provenance["households_in_transactions"] = hh
    provenance["households_match_published"] = hh == config.EXPECTED_HOUSEHOLDS
    print(f"[download]   households: {hh:,} "
          f"(expected {config.EXPECTED_HOUSEHOLDS:,}) "
          f"[{'ok' if hh == config.EXPECTED_HOUSEHOLDS else 'MISMATCH'}]")

    (config.DATA_RAW / "PROVENANCE.json").write_text(json.dumps(provenance, indent=2))
    print(f"[download] wrote {config.DATA_RAW / 'PROVENANCE.json'}")

    if not ok or hh != config.EXPECTED_HOUSEHOLDS:
        print("\nWARNING: the downloaded data does not match the published "
              "shape. Results will not be comparable to this repository's "
              "reported figures.", file=sys.stderr)
        return 1
    print("\n[download] all integrity checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
