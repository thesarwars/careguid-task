from rest_framework.authtoken.models import Token


def issue_token(user) -> str:
    """Return the user's API token, creating it on first login."""
    token, _ = Token.objects.get_or_create(user=user)
    return token.key


def revoke_token(user) -> None:
    Token.objects.filter(user=user).delete()
