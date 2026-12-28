from streamlit.testing.v1 import AppTest


def test_app_loads_and_demo_works():
    app = AppTest.from_file("app.py")
    app.run(timeout=30)
    assert not app.exception
    demo = next(button for button in app.button if button.label == "Load Demo Project")
    demo.click().run(timeout=30)
    assert not app.exception
