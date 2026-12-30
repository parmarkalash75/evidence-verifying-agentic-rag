"""Run every query in queries.sql on the database and save each answer. Free."""

import re
import sqlite3

import pandas as pd

from build_database import DATABASE, HERE


def queries() -> dict[str, str]:
    parts = re.split(r"^-- name: (\S+)\n", (HERE / "queries.sql").read_text(), flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2]))


def main() -> None:
    out = HERE / "results/sql"
    out.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DATABASE) as db:
        for name, sql in queries().items():
            t = pd.read_sql(sql, db)
            t.to_csv(out / f"{name}.csv", index=False)
            print(f"\n{name}\n{t.to_string(index=False)}")


if __name__ == "__main__":
    main()
