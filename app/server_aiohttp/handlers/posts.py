import aiohttp_jinja2
from aiohttp import web
from aiohttp_session import get_session

from models.post import MAX_POST_LENGTH, PostModel


class PostCreateView(web.View):
    """Create a text post for the currently authenticated user."""

    async def post(self) -> web.HTTPFound:
        session = await get_session(self.request)
        user_id = session.get("user_id")
        if user_id is None:
            raise web.HTTPUnauthorized(text="Authentication is required")

        try:
            user_id = int(user_id)
        except (TypeError, ValueError):
            session.pop("user_id", None)
            raise web.HTTPUnauthorized(text="Authentication is required")

        if self.request.content_type != "application/x-www-form-urlencoded":
            raise web.HTTPUnsupportedMediaType(
                text="Expected application/x-www-form-urlencoded"
            )

        data = await self.request.post()
        message = data.get("message", "")
        if not isinstance(message, str):
            raise web.HTTPBadRequest(text="Post message must be text")

        message = message.strip()
        if not message:
            raise web.HTTPBadRequest(text="Post message cannot be empty")
        if len(message) > MAX_POST_LENGTH:
            raise web.HTTPRequestEntityTooLarge(
                max_size=MAX_POST_LENGTH,
                actual_size=len(message),
            )

        await PostModel.create_post(
            self.request.app["db"]._get_pool(),
            user_id,
            message,
        )
        raise web.HTTPFound(location=self.request.app.router["index"].url_for())
