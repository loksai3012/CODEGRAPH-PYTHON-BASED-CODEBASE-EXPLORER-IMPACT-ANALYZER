from auth_tokens import verify_token


def refresh_session(token):
    return verify_token(token)
