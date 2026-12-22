import aiohttp_jinja2
from aiohttp import web
from aiohttp_session import get_session

from models.user import UserModel


class ProfileView(web.View):
    """Display the current user's profile and avatar."""

    @aiohttp_jinja2.template("profile.html")
    async def get(self) -> dict:
        session = await get_session(self.request)
        user_id = session.get("user_id")
        if user_id is None:
            raise web.HTTPFound(location=self.request.app.router["login"].url_for())

        try:
            user = await UserModel.get_by_id(
                self.request.app["db"]._get_pool(), int(user_id)
            )
        except (TypeError, ValueError):
            user = None

        if user is None:
            session.pop("user_id", None)
            raise web.HTTPFound(location=self.request.app.router["login"].url_for())

        return {"profile_user": dict(user)}
