from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpResponse
from ninja import Schema
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth
from ninja_jwt.tokens import RefreshToken, TokenError

from .schemas import ChangePasswordSchema, EinladungRegisterSchema, RegisterSchema, UpdateProfileSchema, UserSchema

User = get_user_model()

_REFRESH_COOKIE = 'refresh_token'
_COOKIE_PATH = '/api/auth/'
_COOKIE_MAX_AGE = 7 * 24 * 3600  # 7 Tage


def _cookie_kwargs(request) -> dict:
    return {
        'httponly': True,
        'secure': not settings.DEBUG,
        'samesite': 'Lax',
        'max_age': _COOKIE_MAX_AGE,
        'path': _COOKIE_PATH,
    }


class LoginSchema(Schema):
    username: str
    password: str


class AccessTokenResponse(Schema):
    access: str


@api_controller('/auth', tags=['Auth'])
class AuthController:

    @route.post('/login', response=AccessTokenResponse, auth=None)
    def login(self, request, data: LoginSchema, response: HttpResponse):
        user = authenticate(request, username=data.username, password=data.password)
        if user is None or not user.is_active:
            raise HttpError(401, 'Ungültige Anmeldedaten')
        refresh = RefreshToken.for_user(user)
        response.set_cookie(_REFRESH_COOKIE, str(refresh), **_cookie_kwargs(request))
        return {'access': str(refresh.access_token)}

    @route.post('/token-refresh', response=AccessTokenResponse, auth=None)
    def token_refresh(self, request, response: HttpResponse):
        token_str = request.COOKIES.get(_REFRESH_COOKIE)
        if not token_str:
            raise HttpError(401, 'Kein Refresh-Token vorhanden')
        try:
            old_refresh = RefreshToken(token_str)
            user = User.objects.get(pk=old_refresh['user_id'])
        except (TokenError, User.DoesNotExist):
            response.delete_cookie(_REFRESH_COOKIE, path=_COOKIE_PATH)
            raise HttpError(401, 'Refresh-Token ungültig oder abgelaufen')
        new_refresh = RefreshToken.for_user(user)
        response.set_cookie(_REFRESH_COOKIE, str(new_refresh), **_cookie_kwargs(request))
        return {'access': str(new_refresh.access_token)}

    @route.post('/token-logout', response={204: None}, auth=None)
    def token_logout(self, request, response: HttpResponse):
        response.delete_cookie(_REFRESH_COOKIE, path=_COOKIE_PATH)
        return 204, None

    @route.post('/register', response=UserSchema, auth=None)
    def register(self, request, data: RegisterSchema):
        if not getattr(settings, 'ALLOW_REGISTRATION', True):
            raise HttpError(403, 'Registration is disabled')

        if User.objects.filter(username=data.username).exists():
            raise HttpError(400, 'Username already taken')

        if User.objects.filter(email=data.email).exists():
            raise HttpError(400, 'Email already in use')

        try:
            validate_password(data.password)
        except DjangoValidationError as e:
            raise HttpError(400, ' '.join(e.messages))

        user = User.objects.create_user(
            username=data.username,
            email=data.email,
            password=data.password,
        )
        return {'id': user.id, 'username': user.username, 'email': user.email,
                'is_staff': user.is_staff, 'groups': [], 'permissions': []}

    @route.get('/einladung/{token}', auth=None)
    def get_einladung(self, request, token: str):
        from vereinsverwaltung.models import VereinsEinladung
        try:
            import uuid
            einladung = VereinsEinladung.objects.select_related('verein').get(token=uuid.UUID(token))
        except (VereinsEinladung.DoesNotExist, ValueError):
            raise HttpError(404, 'Einladung nicht gefunden')
        if einladung.ist_abgelaufen():
            raise HttpError(410, 'Diese Einladung ist abgelaufen')
        return {
            'email': einladung.email,
            'verein_name': einladung.verein.name,
            'rolle': einladung.rolle,
        }

    @route.post('/einladung/{token}/registrieren', response=UserSchema, auth=None)
    def register_via_einladung(self, request, token: str, data: EinladungRegisterSchema):
        from django.contrib.auth.models import Group
        from vereinsverwaltung.models import VereinsEinladung
        try:
            import uuid
            einladung = VereinsEinladung.objects.select_related('verein').get(token=uuid.UUID(token))
        except (VereinsEinladung.DoesNotExist, ValueError):
            raise HttpError(404, 'Einladung nicht gefunden')
        if einladung.ist_abgelaufen():
            raise HttpError(410, 'Diese Einladung ist abgelaufen')

        if User.objects.filter(username=data.username).exists():
            raise HttpError(400, 'Username already taken')
        if User.objects.filter(email=einladung.email).exists():
            raise HttpError(400, 'Email already in use')

        try:
            validate_password(data.password)
        except DjangoValidationError as e:
            raise HttpError(400, ' '.join(e.messages))

        user = User.objects.create_user(
            username=data.username,
            email=einladung.email,
            password=data.password,
        )
        einladung.verein.mitarbeiter.add(user)
        try:
            gruppe = Group.objects.get(name=einladung.rolle)
            user.groups.add(gruppe)
        except Group.DoesNotExist:
            pass
        einladung.delete()

        groups = list(user.groups.values_list('name', flat=True))
        return {'id': user.id, 'username': user.username, 'email': user.email,
                'is_staff': user.is_staff, 'groups': groups, 'permissions': []}

    @route.get('/me', response=UserSchema, auth=JWTAuth())
    def me(self, request):
        user = request.user
        return {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'is_staff': user.is_staff,
            'groups': list(user.groups.values_list('name', flat=True)),
            'permissions': sorted(user.get_all_permissions()),
        }

    @route.patch('/profile', response=UserSchema, auth=JWTAuth())
    def update_profile(self, request, data: UpdateProfileSchema):
        user = request.user
        if data.email and data.email != user.email:
            if User.objects.filter(email=data.email).exclude(pk=user.pk).exists():
                raise HttpError(400, 'Email already in use')
            user.email = data.email
            user.save()
        return {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'is_staff': user.is_staff,
            'groups': list(user.groups.values_list('name', flat=True)),
            'permissions': sorted(user.get_all_permissions()),
        }

    @route.post('/change-password', auth=JWTAuth())
    def change_password(self, request, data: ChangePasswordSchema):
        user = request.user
        if not user.check_password(data.current_password):
            raise HttpError(400, 'Current password is incorrect')
        try:
            validate_password(data.new_password)
        except DjangoValidationError as e:
            raise HttpError(400, ' '.join(e.messages))
        user.set_password(data.new_password)
        user.save()
        return {'detail': 'ok'}
