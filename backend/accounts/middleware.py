from urllib.parse import urlencode

from django.http import HttpResponseRedirect


class AdminMFAMiddleware:
    """
    Erzwingt MFA für alle Django-Admin-Seiten außer Login, Logout und der MFA-Seite selbst.
    Nach erfolgreichem MFA setzt die View admin_mfa_verified=True in der Session.
    """

    _EXEMPT = {'/django-admin/login/', '/django-admin/logout/', '/django-admin/mfa-verify/'}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
                request.path.startswith('/django-admin/')
                and request.path not in self._EXEMPT
                and request.user.is_authenticated
                and not request.session.get('admin_mfa_verified')
        ):
            params = urlencode({'next': request.get_full_path()})
            return HttpResponseRedirect(f'/django-admin/mfa-verify/?{params}')

        return self.get_response(request)
