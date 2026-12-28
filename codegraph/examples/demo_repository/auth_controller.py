from auth_service import login_user


def handle_login(token):
    return login_user(token)
