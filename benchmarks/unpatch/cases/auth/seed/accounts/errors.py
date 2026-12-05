class AuthError(Exception):
    """Authentication failed. Shown to the user as a generic "sign-in failed"."""


class RateLimited(AuthError):
    pass


class ValidationError(Exception):
    pass


class PermissionDenied(Exception):
    pass
