from streamlit.testing.v1 import AppTest

from app.config import ROOT
from app.llm_client import LLMClient


def test_default_offline_app(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("AppTest must not call a model")

    monkeypatch.setattr(LLMClient, "complete_json_with_repair", forbidden)
    app = AppTest.from_file(str(ROOT / "app/web/streamlit_app.py")).run()
    assert not app.exception
    assert len(app.tabs) == 2 and app.sidebar.checkbox[0].value is True
    assert "离线" in app.sidebar.radio[0].value
    assert any(item.label == "离线结论" and item.value == "Conditional-Go" for item in app.metric)
