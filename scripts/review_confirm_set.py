"""Apply the blind review to the confirmation set. Rules: questions/CONFIRM_RULES.md.

Written before any system had seen these questions. `n` is the place in the drawn order.
Reads questions/confirm_drawn.csv; writes questions/confirm.csv and questions/confirm_changes.csv.
"""

import pandas as pd

M, K, B = 1e6, 1e3, 1e9
SCALE = "the page's unit was lost or wrong"
SIGN = "asks for a difference or a size, so either sign is fair"
UP = "key is upside down"
# n: (kind, value, scale, either_sign, reason). None keeps the old kind, value or sign.
CORRECT = {
    1: (None, None, M, True, SCALE),
    53: ("percent", 0, 1, None, "a rate, so a percentage"),
    84: (None, 3170800, 1, None, "the page states the total"),
    87: (None, (4279 - 23794) / 23794 * 100, 1, None, "key runs from 2002 to 2001"),
    106: (None, (2.1 + 0.7) / 2, M, None, "key includes 2011"),
    112: (None, (35.3 - 69.8) / 69.8 * 100, 1, None, "key runs from 2002 to 2001"),
    124: (None, (93.21 - 101.88) / 101.88 * 100, 1, None, "key runs from lowest to highest"),
    127: (None, 1056 - 1058, M, None, "key starts from the end of fiscal 2006"),
    128: (None, (160468 - 156925) / 156925 * 100, 1, None, "key starts from 2012, not 2011"),
    137: (None, 7781.7, M, True, SCALE),
    168: (None, 691 / 680, 1, None, "key uses the net ending figure"),
    189: (None, (118 - 107) / 107 * 100, 1, None, "key starts from the end of 2011"),
    242: (None, 24471 / 61900 * 100, 1, None, "key divides by another line"),
    244: (None, 522, M, None, "key divides the revenue by its own share"),
    277: (None, 793, M, None, "key adds the amortization to the original value"),
    293: (None, 7.2 / 48.4 * 100, 1, None, "key divides by 41.2, question says 48.4"),
    306: (None, (265915 - 372725) / 372725 * 100, 1, True, "key divides by the later year"),
    333: (None, 1652 / 5616 * 100, 1, None, "key divides by owned plus leased"),
    337: (None, 13 * 111 / 89, M, None, "key does not use the OPEB cost"),
    340: (None, 1, 1, None, "6 years is less than 10"),
    356: (None, 613 * 0.37, M, None, "key takes the share of the wrong line"),
    373: (None, 168872 / 294520 * 100, 1, None, "key divides by a subtotal"),
    387: (None, 86 / 306 * 100, 1, None, "key adds goodwill"),
    391: (None, 4462 - 1290, M, None, "key leaves out non-operating expense"),
    249: (None, 2768045, 1, None, "the page states the number bought back"),
    404: (None, (10.0 - 18.5) / 18.5 * 100, 1, True, "key compares the balances, not the expense"),
    411: (None, 3007951 / 12508023 * 100, 1, None, "key uses other figures"),
    414: (None, 282041 - 257541, K, None, "key runs from after to before"),
    460: (None, (1.46 - 1.54) / 1.54 * 100, 1, True, "key multiplies instead of dividing"),
    482: ("ratio", None, 1, None, "turnover is a ratio"),
    502: (None, 10.2 / (15.8 + 10.2) * 100, 1, None, "key is not a tax rate"),
    503: (None, 37, 1, None, "key uses the next year"),
    510: (None, (1375 - 943) / 943 * 100, 1, None, "key uses ending balances"),
    517: (None, (251.24 - 174.28) / 174.28 * 100, 1, None, "key stops at 2015"),
    525: (None, 696 / 7968, 1, None, "key uses 2018 only"),
    570: (None, 1334 - 1361, M, None, "key compares treasury shares with themselves"),
    585: (None, 69.01 - 100, 1, None, "key uses the Series B line"),
    599: (None, 842059 / 1658771 * 100, 1, None, "key divides by another month"),
}  # fmt: skip
for unit, places in {
    M: [9, 13, 51, 60, 90, 126, 136, 186, 237, 258, 287, 331, 402, 429, 437, 443, 511, 561],
    K: [91, 236, 462, 471, 487, 559, 565],
    B: [58, 181],
    1: [146, 209, 317, 568],
}.items():
    CORRECT |= {n: (None, None, unit, True if n == 568 else None, SCALE) for n in places}
del CORRECT[60]  # removed below
CORRECT |= {
    n: (None, None, None, True, SIGN)
    for n in [35, 37, 76, 78, 108, 117, 157, 167, 211, 279, 304, 318, 321, 330, 345, 347, 401,
              505, 508, 522, 541, 576, 593]
}  # fmt: skip
REMOVE = {
    # the page lacks what is needed
    "A": [60, 266],
    # two or more fair readings, or no company named and nothing else that settles it
    "B": [6, 25, 29, 31, 38, 49, 131, 153, 160, 161, 179, 187, 195, 199, 210, 216, 218, 246, 257,
          259, 270, 272, 273, 328, 357, 361, 363, 366, 438, 444, 455, 461, 465, 483, 484, 489,
          498, 529, 547, 574],
    # the question contradicts the page
    "C": [19, 65, 110, 194, 202, 212, 238, 248, 276, 335, 343, 351, 380, 405, 406, 417, 420,
          422, 433, 475, 500, 501, 509, 539],
}  # fmt: skip


def main():
    rows = pd.read_csv("questions/confirm_drawn.csv")
    rows["value"] = rows.value.astype(float)
    gone = {n: code for code, ns in REMOVE.items() for n in ns}
    assert not set(gone) & set(CORRECT), set(gone) & set(CORRECT)
    changes = []
    for n, code in gone.items():
        changes.append({"n": n, "id": rows.id[n], "action": "remove", "reason": code})
    for n, (kind, value, scale, either, why) in CORRECT.items():
        old = f"{rows.kind[n]} {rows.value[n]:.6g} x {rows.scale[n]:g}"
        if kind:
            rows.loc[n, "kind"] = kind
        if value is not None:
            rows.loc[n, "value"] = value
        if scale is not None:
            rows.loc[n, "scale"] = scale
        if either is not None:
            rows.loc[n, "either_sign"] = either
        new = f"{rows.kind[n]} {rows.value[n]:.6g} x {rows.scale[n]:g}"
        changes.append({"n": n, "id": rows.id[n], "action": "correct", "reason": why,
                        "old": old, "new": new})  # fmt: skip
    kept = rows.drop(index=list(gone))
    kept.to_csv("questions/confirm.csv", index=False)
    pd.DataFrame(changes).sort_values("n").to_csv("questions/confirm_changes.csv", index=False)
    codes = {code: len(ns) for code, ns in REMOVE.items()}
    only_sign = sum(why == SIGN for *_, why in CORRECT.values())
    print(f"kept {len(kept)} ({kept.answerable.sum()} answerable), removed {len(gone)} {codes}, "
          f"corrected {len(CORRECT)} ({only_sign} only to accept either sign)")  # fmt: skip


if __name__ == "__main__":
    main()
