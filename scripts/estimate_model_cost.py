P = {
    "Claude Haiku 5.5": (0.1, 0.5),
    "GPT-6 Luna": (0.1, 0.5),
    "Gemini 3.5 Flash-Lite": (0.3, 2.5),
    "GPT-6.1 Terra": (1, 5),
    "Gemini 3.8 Flash (2027)": (1.5, 7.5),
    "Claude Sonnet 5.6": (2, 10),
    "Claude Opus 5.6": (4, 20),
}
c = lambda m, i, o: (i * P[m][0] + o * P[m][1]) / 1e6
# calls
wp = 4 * 200 * 3 + 200 * 10 * 1.5
cp = 200 * 10 * 1.5
wf = 4 * 500 + 500 * 1.5
cf = 500 * 1.5
W, C = wp + wf, cp + cf
print("writer", W, "checker", C, "practice", wp + cp, "final", wf + cf, "final worst", 2000 + 3000)
J = 7500  # Ragas-type judge calls 3k in/.5k out
for m in P:
    f = lambda o: (W + C) * c(m, 6000, o)  # noqa: B023
    print(
        f"{m:26} per call {c(m, 6000, 1500):.5f} low(500 out) {f(500):.0f} mid(1500) {f(1500):.0f} high(3000) {f(3000):.0f} final-run mid {(wf + cf) * c(m, 6000, 1500):.1f} judge {J * c(m, 3000, 500):.1f}"
    )
h, s = "Claude Haiku 5.5", "Claude Sonnet 5.6"
for o in (500, 1500, 3000):
    print("H writes S checks", o, W * c(h, 6000, o) + C * c(s, 6000, o))
print("sonnet trial 300 checks", 300 * c(s, 6000, 1500))
