from pathlib import Path

from streamlit.testing.v1 import AppTest

import codegraph.components.repository_ui as repository_ui
import codegraph.config.settings as settings

ROOT = Path(__file__).resolve().parents[1]


def test_streamlit_starts_loads_demo_searches_and_analyzes_impact(
    monkeypatch, tmp_path: Path
):
    data_dir = tmp_path / "app-data"
    monkeypatch.setattr(settings, "DATA_DIR", data_dir)
    monkeypatch.setattr(settings, "DATABASE_PATH", data_dir / "codegraph.sqlite")
    monkeypatch.setattr(settings, "CODEGRAPH_CACHE_DIR", data_dir / "repositories")
    monkeypatch.setattr(repository_ui, "DATA_DIR", data_dir)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    assert not app.exception
    next(
        button for button in app.button if button.label == "Load Demo Project"
    ).click().run()

    assert not app.exception
    assert {metric.label: metric.value for metric in app.metric} == {
        "Python files": "5",
        "Functions": "5",
        "Classes": "0",
        "Methods": "0",
        "Resolved imports": "3",
        "Resolved calls": "3",
        "Unresolved calls": "0",
        "Warnings": "0",
    }

    app.text_input(key="symbol_search").set_value("verify_token").run()
    assert app.session_state["selected_symbol_id"] == (
        "function:auth_tokens:verify_token:1"
    )
    assert any("Click Analyze Impact" in item.value for item in app.info)
    symbol_selector = next(
        item for item in app.selectbox if item.label == "Selected symbol"
    )
    assert len(symbol_selector.options) == 1
    next(
        button for button in app.button if button.label == "Analyze Impact"
    ).click().run()
    assert not app.exception
    output = "\n".join(element.value for element in app.get("markdown"))
    assert "login_user" in output
    assert "refresh_session" in output
    assert "handle_login" in output
    assert "generate_report" not in output
