"""Open the dashboard without a browser, move a slider and check that the numbers follow."""

from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_dashboard_opens_and_reacts():
    app = AppTest.from_file(str(Path(__file__).parent.parent / "dashboard.py"), default_timeout=60)
    app.run()
    assert not app.exception
    cheapest = next(m for m in app.metric if m.label == "Cheapest way of working")
    assert cheapest.value == "$5.39 a question"
    app.select_slider[0].set_value(1000).run()
    assert not app.exception
    cheapest = next(m for m in app.metric if m.label == "Cheapest way of working")
    assert cheapest.value == "$13.16 a question"  # the same as in cost_final_scenarios.csv
    for version in ("basic", "labels", "two_way", "rerank"):
        app.selectbox(key="version").set_value(version).run()
        assert not app.exception


def test_saved_answers_can_be_looked_through():
    app = AppTest.from_file(str(Path(__file__).parent.parent / "dashboard.py"), default_timeout=60)
    app.run()
    counts = [o.split("(")[1][:-1] for o in app.radio(key="kind").options]
    assert sum(map(int, counts)) == 981 and counts[1] == "34"  # as in FINAL_TEST.md
    for kind in ("Wrong", "Passed to a person", "Right"):
        app.radio(key="kind").set_value(kind).run()
        assert not app.exception
        for n in range(3):
            app.selectbox(key="question").select_index(n).run()
            assert not app.exception
