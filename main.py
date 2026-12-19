from contextlib import asynccontextmanager

import uvicorn
from sqlalchemy import select

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.authentication import AuthenticationMiddleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

from routes.urls import routes as app_routes
from db_config.storage_config import async_session
from db_config.settings import settings
from db_startup.db import on_app_startup, on_app_shutdown

from account.models import User
from account.middleware import JwtBackend
from auth_privileged.opt_slc import get_privileged_user
from auth_privileged.middleware import PrivilegedBackend
from auth_privileged.auth import PrivilegedMiddleware

templates = Jinja2Templates(directory="templates")


@asynccontextmanager
async def lifespan(app):
    await on_app_startup()
    yield
    await on_app_shutdown()


async def homepage(request):
    async with async_session() as session:
        prv = await get_privileged_user(request, session)
    return templates.TemplateResponse(request, "index.html", {"prv": prv})


async def details(request):
    if not request.user.is_authenticated:
        return RedirectResponse("/account/login", status_code=302)
    id = request.path_params["id"]
    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.id == id, User.id == request.user.user_id)
        )
        detail = result.scalars().first()
        prv = await get_privileged_user(request, session)
    if detail is None:
        return RedirectResponse("/account/list", status_code=302)
    return templates.TemplateResponse(
        request, "auth/details.html", {"i": detail, "prv": prv}
    )


async def func_add(request):
    request.session["my_var"] = "1234"
    request.session.update({"data": "session_data"})
    return RedirectResponse("/", status_code=302)


async def func_clear(request):
    request.session.clear()
    return RedirectResponse("/", status_code=302)


async def messages(request):
    msg = request.query_params.get("msg", "")
    return templates.TemplateResponse(request, "messages.html", {"msg": msg})


async def error(request):
    raise RuntimeError("Oh no")


async def not_found(request, exc):
    return templates.TemplateResponse(request, "404.html", status_code=404)


async def server_error(request, exc):
    return templates.TemplateResponse(request, "500.html", status_code=500)


middleware = [
    Middleware(
        TrustedHostMiddleware,
        allowed_hosts=[h.strip() for h in settings.ALLOWED_HOSTS.split(",") if h.strip()],
    ),
    Middleware(
        SessionMiddleware,
        secret_key=settings.SECRET_KEY,
        session_cookie="session1",
        same_site="lax",
        https_only=not settings.DEBUG,
    ),
    Middleware(
        PrivilegedMiddleware,
        backend=PrivilegedBackend(
            key=str(settings.SECRET_KEY), algorithm=settings.JWT_ALGORITHM
        ),
    ),
    Middleware(
        AuthenticationMiddleware,
        backend=JwtBackend(
            key=str(settings.SECRET_KEY), algorithm=settings.JWT_ALGORITHM
        ),
    ),
]


routes = [
    Route("/", homepage),
    Route("/addsession", func_add),
    Route("/clearsession", func_clear),
    Route("/messages", messages),
    Route("/error", error),
    Route("/details/{id:int}", details),
    Mount("/static", StaticFiles(directory="static"), name="static"),
    *app_routes,
]

app = Starlette(
    debug=settings.DEBUG,
    routes=routes,
    middleware=middleware,
    exception_handlers={404: not_found, 500: server_error},
    lifespan=lifespan,
)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)