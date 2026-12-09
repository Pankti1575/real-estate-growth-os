"""Sign in, refresh, sign out.

The refresh token lives only in an httpOnly cookie (JavaScript cannot read it, so an XSS bug
cannot steal it). The access token is returned in the JSON body and kept in memory by the
frontend. Endpoints that act on the cookie (/refresh, /logout) also require the CSRF header:
the frontend copies the readable `csrf_token` cookie into `X-CSRF-Token` (SRS SEC-APP-003).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession
from app.core.exceptions import PermissionDeniedError
from app.core.security import csrf_tokens_match, new_csrf_token
from app.modules.auth import service
from app.modules.auth.schemas import LoginRequest, MeRead, TokenResponse
from app.modules.users.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

_REFRESH_COOKIE_PATH = f"{settings.api_v1_prefix}/auth"


def require_csrf(request: Request) -> None:
    if not csrf_tokens_match(
        request.cookies.get(settings.csrf_cookie_name), request.headers.get("X-CSRF-Token")
    ):
        raise PermissionDeniedError("Missing or invalid CSRF token")


def _set_cookies(response: Response, tokens: service.IssuedTokens) -> None:
    secure = not settings.is_local
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=tokens.refresh_token,
        max_age=tokens.refresh_ttl,
        httponly=True,
        secure=secure,
        samesite="strict",
        path=_REFRESH_COOKIE_PATH,
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=new_csrf_token(),
        max_age=tokens.refresh_ttl,
        httponly=False,  # the frontend must read it to echo it back in a header
        secure=secure,
        samesite="strict",
        path="/",
    )


def _clear_cookies(response: Response) -> None:
    response.delete_cookie(settings.refresh_cookie_name, path=_REFRESH_COOKIE_PATH)
    response.delete_cookie(settings.csrf_cookie_name, path="/")


def _token_response(user: User, tokens: service.IssuedTokens, response: Response) -> TokenResponse:
    _set_cookies(response, tokens)
    return TokenResponse(
        access_token=tokens.access_token,
        expires_in=tokens.access_ttl,
        user=service.build_me(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, response: Response, db: DbSession) -> TokenResponse:
    user = service.authenticate(db, body.email, body.password)
    tokens = service.start_session(db, user, remember_me=body.remember_me)
    return _token_response(user, tokens, response)


@router.post("/token", response_model=TokenResponse, summary="Login (form) for Swagger UI")
def login_form(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], response: Response, db: DbSession
) -> TokenResponse:
    """Same as /login, but takes form fields so the 'Authorize' button in /docs works.
    Type your email in the `username` box."""
    user = service.authenticate(db, form.username, form.password)
    tokens = service.start_session(db, user, remember_me=False)
    return _token_response(user, tokens, response)


@router.post("/refresh", response_model=TokenResponse, dependencies=[Depends(require_csrf)])
def refresh(request: Request, response: Response, db: DbSession) -> TokenResponse:
    user, tokens = service.refresh_session(db, request.cookies.get(settings.refresh_cookie_name))
    return _token_response(user, tokens, response)


@router.post(
    "/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)]
)
def logout(request: Request, response: Response, db: DbSession) -> None:
    service.end_session(db, request.cookies.get(settings.refresh_cookie_name))
    _clear_cookies(response)


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(user: CurrentUser, response: Response, db: DbSession) -> None:
    service.sign_out_everywhere(db, user)
    _clear_cookies(response)


@router.get("/me", response_model=MeRead)
def me(user: CurrentUser) -> MeRead:
    return service.build_me(user)
