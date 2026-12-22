import aiohttp_jinja2
from aiohttp import web
from aiohttp_session import get_session

from models.post import PostModel
from models.user import UserModel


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
