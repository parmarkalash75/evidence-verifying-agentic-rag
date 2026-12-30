"""Work out the memo answer key from figures Claude read in the reports before any system ran.

Most inputs are also checked here to be printed in the report.
"""

import csv
import re
from pathlib import Path

R = {  # in millions, as printed; Accenture prints thousands
    "Accenture": {"rev": (69672.977, 64896.464, 64111.745), "op": (10225.664, 9595.847), "net": 7832.400, "own": 7678.433,
        "cfo": 11474.399, "debt": 99.963 + 4967.226, "eq": 32240.967, "int": 228.555, "ca": 28900.689,
        "cl": 20352.097, "gw": 22536.416, "ta": 65394.897, "america": [35056.715 / 69672.977 * 100, 45, 50], "top": None, "att": [14]},
    "Cognizant": {"rev": (21108, 19736, 19353), "op": (3389, 2892), "net": 2230, "cfo": 2883, "debt": 33 + 543,
        "eq": 15015, "int": 37, "ca": 7818, "cl": 3659, "gw": 7106, "ta": 20692, "america": [15780 / 21108 * 100], "top": None, "att": [13.9]},
    # DXC prints no operating income line. This is revenue less its four operating cost lines.
    "DXC": {"rev": (12644, 12871, 13667), "op": (12644 - 9613 - 1402 - 1160 - 115, 12871 - 9770 - 1348 - 1287 - 153),
        "net": 28, "cfo": 1248, "debt": 3552 - 174, "eq": 3209, "int": 216, "ca": 5362, "cl": 3939, "gw": 527, "ta": 12890,
        "america": [3209 / 12644 * 100], "top": None, "att": None},
    "Infosys": {"rev": (20158, 19277, 18562), "op": (4085, 4071), "net": 3316, "cfo": 4039, "debt": 0, "eq": 9840,
        "int": 47, "ca": 10912, "cl": 5516, "gw": 1278, "ta": 16446, "america": [11304 / 20158 * 100], "top": [20.5], "att": None},
    "Wipro": {"rev": (926240, 890884, 897603), "op": (151251, 151271), "net": 132655, "cfo": 149316,
        "debt": 1962 + 165912, "eq": 887877, "int": 14577, "ca": 826354, "cl": 403232, "gw": 387399, "ta": 1419262,
        "america": [60, 553186 / 926240 * 100, (305571 + 269077) / 926240 * 100, 33.2 + 29.2], "top": [23.7], "att": None},
}  # fmt: skip
NOTE = {
    ("DXC", "op_margin_now"): "no such line in the report; handing over is also right",
    ("DXC", "op_margin_before"): "no such line in the report; handing over is also right",
    ("DXC", "interest_cover"): "no operating income line; handing over is also right",
    (
        "Accenture",
        "net_margin",
    ): "second value: the part that belongs to Accenture's own shareholders",
    (
        "Accenture",
        "debt_to_equity",
    ): '"Other" debt is mostly leases with no exact split; handing over is also right',
}


def main():
    rows = []
    for co, r in R.items():
        a, b, c = r["rev"]
        answers = {
            "growth_now": [(a - b) / b * 100], "growth_before": [(b - c) / c * 100], "revenue": [a],
            "op_margin_now": [r["op"][0] / a * 100], "op_margin_before": [r["op"][1] / b * 100],
            "net_margin": [x / a * 100 for x in (r["net"], r.get("own", r["net"]))], "cash_margin": [r["cfo"] / a * 100],
            "debt": [r["debt"]], "debt_to_equity": [r["debt"] / r["eq"]],
            "interest_cover": [r["op"][0] / r["int"]], "current_ratio": [r["ca"] / r["cl"]],
            "america_share": r["america"], "top_ten": r["top"], "attrition": r["att"],
            "goodwill_share": [r["gw"] / r["ta"] * 100],
        }  # fmt: skip
        text = Path(f"reports/{co}.txt").read_text()
        have = {float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", text)}
        scale = 1000 if co == "Accenture" else 1
        for k in ("rev", "net", "cfo", "eq", "int", "ca", "cl", "gw", "ta"):
            for x in r[k] if isinstance(r[k], tuple) else [r[k]]:
                assert round(x * scale, 3) in have, (co, k, x)
        for q, v in answers.items():
            rows.append([co, q, ";".join(f"{x:.6g}" for x in v) if v is not None else "not in report",
                         NOTE.get((co, q), "")])  # fmt: skip
    with open("questions/memo_key.csv", "w", newline="") as f:
        csv.writer(f).writerows([["company", "question", "answers", "note"], *rows])


if __name__ == "__main__":
    main()
