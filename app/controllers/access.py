"""Server-side access control shared by all controllers."""
from functools import wraps

from flask import abort, flash
from flask_login import current_user, login_required

from ..services.errors import NotFound, PermissionDenied, ServiceError


def role_required(role):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role != role:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def run_service(action, success_message=None):
    """Run a service call and translate its errors into HTTP responses / messages."""
    try:
        action()
    except PermissionDenied:
        abort(403)
    except NotFound:
        abort(404)
    except ServiceError as error:
        flash(str(error), "error")
        return False
    if success_message:
        flash(success_message, "success")
    return True
