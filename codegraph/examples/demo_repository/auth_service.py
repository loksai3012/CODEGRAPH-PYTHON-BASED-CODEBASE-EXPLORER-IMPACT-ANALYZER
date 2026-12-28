from auth_tokens import verify_token as check_token


def login_user(token):
    return check_token(token)
