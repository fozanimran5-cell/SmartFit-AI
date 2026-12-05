from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user, login_required


def roles_required(*roles):
    """Restrict route access to authenticated, active users matching one of `roles`."""

    def decorator(view_fn):
        @wraps(view_fn)
        @login_required
        def wrapped(*args, **kwargs):
            if not current_user.is_active:
                flash("Your account is currently suspended. Please contact support.", "danger")
                return redirect(url_for("auth.login"))
            if current_user.role not in roles:
                abort(403)
            return view_fn(*args, **kwargs)

        return wrapped

    return decorator
