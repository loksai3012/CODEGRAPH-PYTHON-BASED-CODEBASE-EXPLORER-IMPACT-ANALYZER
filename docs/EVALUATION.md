# Evaluation Checklist

- Confirm Python 3.12 is in use.
- Run `ruff check .`.
- Run `ruff format --check .`.
- Run `python -m pytest`.
- Start `streamlit run app.py`.
- Load the demo.
- Select `verify_token`.
- Verify depth 1 contains `login_user` and `refresh_session`.
- Verify depth 2 contains `handle_login`.
- Confirm `generate_report` is excluded.
- Build the Docker image and verify port 8501.
