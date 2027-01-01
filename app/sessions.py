from flask import request
from flask.sessions import SecureCookieSessionInterface


class RoleSessionInterface(SecureCookieSessionInterface):
    """Separate session cookie for the mandi-owner area (/admin...) and for everything else.

    A browser has one cookie jar for all tabs, so with a single session cookie a second login replaced the
    first. With two cookies, one browser can be logged in as a farmer in one tab and as the mandi owner in
    another at the same time (two different farmers still need two browsers / an incognito window).
    """

    def get_cookie_name(self, app):
        base = app.config["SESSION_COOKIE_NAME"]
        return f"{base}_owner" if request.path.startswith("/admin") else f"{base}_farmer"
