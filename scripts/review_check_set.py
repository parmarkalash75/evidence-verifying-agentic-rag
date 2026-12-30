"""Apply the blind review to the check set. Rules: questions/SELF_CHECK_RULES.md.

Written before any system had seen these questions. `n` is the place in the drawn order.
Writes questions/check.csv and questions/check_changes.csv.
"""

import pandas as pd

M, K, B = 1e6, 1e3, 1e9
SCALE = "the page's unit was lost"  # the number is right, but "million" or similar was missing
# n: (kind, value, scale, either_sign, reason). None keeps the old kind, value or sign.
CORRECT = {
    4: ("percent", (4036 - 4347) / 4347 * 100, 1, None, "key compares the wrong dates"),
    6: (None, None, M, None, SCALE),
    7: (None, None, M, None, SCALE),
    11: ("percent", 248, 1, None, "a return, so a percentage"),
    12: (None, 129.5 - 95.7, M, None, "key starts from the end of 2007, not 1 January 2007"),
    14: (None, 500097 / 1818841, 1, None, "key is upside down"),
    22: (None, 128611 / 377837 * 100, 1, None, "key uses another product's figure"),
    46: (None, -0.75, M, None, "page is in thousands and the figure falls"),
    59: (None, 9978 + 11212, K, None, "key takes off 2005, which was not asked"),
    61: (None, 47, 1, None, "the 32 rigs are part of the 47"),
    78: (None, (1677 - 663) / 663 * 100, 1, None, "key divides the wrong way round"),
    82: (None, None, M, None, SCALE),
    87: (None, (247.0 + 272.9) / 2, M, None, "key is a slip in the sum"),
    97: (None, None, M, None, SCALE),
    98: ("percent", -2.4, 1, None, "percentage points, not a ratio"),
    112: (None, 40.4 / 29 * 100, 1, None, "key is upside down"),
    119: (None, 4331, M, True, "spending, so either sign is fair"),
    129: (None, (998.7 - 1095.9) / 1095.9 * 100, 1, None, "key runs from 2003 to 2002"),
    133: (None, None, M, None, SCALE),
    135: (None, 71.5 - 75.3, M, None, "key starts from the end of 2016"),
    152: (None, 1500 / 10154, 1, None, "key is upside down"),
    157: (None, 319.2 / 145.5 * 100, 1, None, "key divides by the sum of both figures"),
    165: (None, None, M, None, SCALE),
    170: (None, None, K, None, SCALE),
    175: (None, 100, 1, None, "key uses the 2012 figure"),
    196: (None, None, B, None, SCALE),
    201: (None, None, M, None, SCALE),
    224: (None, None, M, None, SCALE),
    227: (None, 65516126 * 18.80, 1, None, "key multiplies the wrong share count"),
    232: (None, None, K, None, SCALE),
    238: (None, 75 + 13, M, None, "key adds a 2016 figure"),
    246: (None, 1604.9 / 2455.4 * 100, 1, None, "key uses the gross figure, not net"),
    272: (None, None, M, None, SCALE),
    276: (None, 3, M, True, "key gives the largest"),
    281: (None, None, B, None, SCALE),
    286: (None, (2590.8 - 1642.1) / 2590.8 * 100, 1, True, "key gives what is left"),
    288: (None, (5363 - 4916) / 4916 * 100, 1, None, "key compares two carrying values"),
    290: (None, 9788 / 41029 * 100, 1, None, "key includes 2019"),
    291: (None, 2.2, M, None, "key squares the figure"),
    314: (None, (19.6 + 19.8 + 21.0) / 3 - 21.0, 1, True, "either sign is fair"),
    317: (None, (23988 - 21963) / 21963 * 100, 1, None, "key is not the increase"),
    321: (None, None, M, None, SCALE),
    353: (None, None, M, None, SCALE),
    358: (None, None, M, None, SCALE),
    385: (None, 34317386, 1, None, "key adds shares still available"),
    395: ("percent", 88 / 3, 1, None, "a tax rate, so a percentage"),
    396: (None, None, 1, True, "asks for the decrease, so either sign is fair"),
}  # fmt: skip
REMOVE = {
    "A": [8, 181, 192, 211, 234, 268, 349, 374],  # the page lacks what is needed
    "B": [28, 63, 71, 85, 104, 108, 128, 162, 177, 193, 205, 233, 245, 360, 388],  # vague
    "C": [86, 116, 118, 134, 149, 156, 159, 191, 202, 212, 277, 351, 372],  # contradicts the page
}


def main():
    rows = pd.read_csv("questions/development.csv")
    rows = rows[rows.set == "check"].drop(columns="set").head(400).reset_index(drop=True)
    gone = {n: code for code, ns in REMOVE.items() for n in ns}
    assert not set(gone) & set(CORRECT)
    changes = []
    for n, code in gone.items():
        changes.append({"n": n, "id": rows.id[n], "action": "remove", "reason": code})
    for n, (kind, value, scale, either, why) in CORRECT.items():
        old = f"{rows.kind[n]} {rows.value[n]:.6g} x {rows.scale[n]:g}"
        if kind:
            rows.loc[n, "kind"] = kind
        if value is not None:
            rows.loc[n, "value"] = value
        if either is not None:
            rows.loc[n, "either_sign"] = either
        rows.loc[n, "scale"] = scale
        new = f"{rows.kind[n]} {rows.value[n]:.6g} x {rows.scale[n]:g}"
        changes.append({"n": n, "id": rows.id[n], "action": "correct", "reason": why,
                        "old": old, "new": new})  # fmt: skip
    kept = rows.drop(index=list(gone))
    kept.to_csv("questions/check.csv", index=False)
    pd.DataFrame(changes).sort_values("n").to_csv("questions/check_changes.csv", index=False)
    print(f"kept {len(kept)} ({kept.answerable.sum()} answerable), removed {len(gone)}, "
          f"corrected {len(CORRECT)}")  # fmt: skip


if __name__ == "__main__":
    main()
