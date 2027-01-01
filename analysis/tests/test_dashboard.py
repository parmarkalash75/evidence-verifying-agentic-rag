"""Open the dashboard without a browser, move a slider and check that the numbers follow."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import streamlit as st
from streamlit.testing.v1 import AppTest

import build_database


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


def test_the_game_can_be_played_to_the_end():
    app = AppTest.from_file(str(Path(__file__).parent.parent / "dashboard.py"), default_timeout=60)
    app.run()
    right = [False, True, False, True, False, True]  # as in final_test_verdicts.csv
    for trust in right:
        app.button(key="trust" if trust else "check").click().run()
        assert not app.exception
        app.button(key="next").click().run()
        assert not app.exception
    assert any("You called 6 of 6 correctly" in h.proto.body for h in app.get("html"))
    app.button(key="again").click().run()
    assert app.button(key="trust")


def test_the_wall_shows_every_question():
    app = AppTest.from_file(str(Path(__file__).parent.parent / "dashboard.py"), default_timeout=60)
    app.run()
    for version, says in {"basic": "492 right, 60 wrong, 429 passed",
                          "agent3": "724 right, 34 wrong, 223 passed"}.items():  # fmt: skip
        app.segmented_control(key="wall").set_value(version).run()
        assert any(says in h.proto.body for h in app.get("html"))


def test_two_visitors_at_once_on_a_cold_start_both_see_every_answer(tmp_path, monkeypatch):
    database = tmp_path / "decisions.db"
    monkeypatch.setattr(build_database, "DATABASE", database)
    st.cache_data.clear()
    st.cache_resource.clear()
    file = str(Path(__file__).parent.parent / "dashboard.py")
    visits = [AppTest.from_file(file, default_timeout=60) for _ in range(2)]
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda app: app.run(), visits))
    assert database.exists()
    for app in visits:
        assert not app.exception
        assert any("724 right, 34 wrong" in h.proto.body for h in app.get("html"))
