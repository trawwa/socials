from datetime import datetime, timezone

import aiohttp_jinja2
import asyncpg
from aiohttp import web
from aiohttp_session import get_session

from models.post import PostModel
from models.user import UserModel, verify_password


async def session_context_processor(request: web.Request) -> dict:
    """Expose the authenticated user's public profile to every Jinja template."""
    session = await get_session(request)
    user_id = session.get("user_id")
    current_user = None

    if user_id is not None:
        try:
            current_user = await UserModel.get_by_id(
                request.app["db"]._get_pool(), int(user_id)
            )
        except (TypeError, ValueError):
            current_user = None

        if current_user is None:
            session.pop("user_id", None)
        else:
            current_user = dict(current_user)

    return {
        "current_user": current_user,
        "is_anonymous": current_user is None,
    }


class IndexView(web.View):
    """Render the home page and the current user's personal wall."""

    @aiohttp_jinja2.template("index.html")
    async def get(self) -> dict:
        session = await get_session(self.request)
        user_id = session.get("user_id")
        posts = []

        if user_id is not None:
            try:
                posts = await PostModel.get_posts_by_user(
                    self.request.app["db"]._get_pool(), int(user_id), limit=20
                )
            except (TypeError, ValueError):
                posts = []

        return {
            "config": self.request.app.get("config"),
            "posts": posts,
            "max_post_length": 5000,
        }


class LoginView(web.View):
    """Authenticate a user and manage the login session."""

    @aiohttp_jinja2.template("login.html")
    async def get(self) -> dict:
        session = await get_session(self.request)
        last_visit = datetime.now(timezone.utc).isoformat()
        session["last_visit"] = last_visit
        return {"last_visit": last_visit}

    async def post(self) -> web.HTTPFound:
        data = await self.request.post()
        email = str(data.get("email", "")).strip().lower()
        password = data.get("password", "")
        if not email or not password:
            raise web.HTTPBadRequest(text="Email and password are required")

        user = await UserModel.get_by_email(
            self.request.app["db"]._get_pool(), email
        )
        if user is None or not verify_password(password, user["password_hash"]):
            raise web.HTTPUnauthorized(text="Invalid email or password")

        session = await get_session(self.request)
        session.clear()
        session["user_id"] = int(user["id"])
        return web.HTTPFound(location=self.request.app.router["index"].url_for())


class LogoutView(web.View):
    """Clear the authenticated session and return to the login page."""

    async def get(self) -> web.HTTPFound:
        session = await get_session(self.request)
        session.clear()
        return web.HTTPFound(location=self.request.app.router["login"].url_for())

    async def post(self) -> web.HTTPFound:
        return await self.get()


class SignupView(web.View):
    """Register a user and redirect to the login page."""

    @aiohttp_jinja2.template("signup.html")
    async def get(self) -> dict:
        return {"error": None}

    async def post(self) -> web.Response:
        data = await self.request.post()
        email = str(data.get("email", "")).strip()
        first_name = str(data.get("first_name", "")).strip()
        last_name = str(data.get("last_name", "")).strip()
        password = data.get("password", "")

        if not email or "@" not in email or not password:
            return aiohttp_jinja2.render_template(
                "signup.html", self.request,
                {"error": "Укажите корректный email и пароль."}, status=400,
            )

        try:
            await UserModel.create_user(
                self.request.app["db"]._get_pool(),
                email, first_name, last_name, password,
            )
        except asyncpg.UniqueViolationError:
            return aiohttp_jinja2.render_template(
                "signup.html", self.request,
                {"error": "Пользователь с таким email уже зарегистрирован."},
                status=409,
            )
        except ValueError as exc:
            return aiohttp_jinja2.render_template(
                "signup.html", self.request, {"error": str(exc)}, status=400,
            )

        raise web.HTTPFound(location=self.request.app.router["login"].url_for())
