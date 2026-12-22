import asyncio

import asyncpg
import aiohttp_jinja2
from aiohttp import web
from aiohttp_session import get_session

from models.friends import FriendsModel


class FriendsView(web.View):
    """List users, show existing friends, and add a friend."""

    async def _current_user_id(self):
        session = await get_session(self.request)
        user_id = session.get("user_id")
        try:
            user_id = int(user_id)
            if user_id <= 0:
                raise ValueError
        except (TypeError, ValueError):
            session.pop("user_id", None)
            raise web.HTTPUnauthorized(text="Authentication is required")
        return user_id

    async def _page_context(self, user_id, search=None, error=None):
        pool = self.request.app["db"]._get_pool()
        users, friends = await asyncio.gather(
            FriendsModel.get_users(pool, user_id, search=search),
            FriendsModel.get_friends(pool, user_id),
        )
        return {
            "users": users,
            "friends": friends,
            "search": search or "",
            "error": error,
        }

    @aiohttp_jinja2.template("friends.html")
    async def get(self):
        user_id = await self._current_user_id()
        search = self.request.query.get("q", "").strip()
        if len(search) > 100:
            raise web.HTTPBadRequest(text="Search query cannot exceed 100 characters")
        return await self._page_context(user_id, search=search)

    async def post(self):
        user_id = await self._current_user_id()
        if self.request.content_type != "application/x-www-form-urlencoded":
            raise web.HTTPUnsupportedMediaType(
                text="Expected application/x-www-form-urlencoded"
            )

        data = await self.request.post()
        try:
            friend_id = int(data.get("friend_id", ""))
        except (TypeError, ValueError):
            raise web.HTTPBadRequest(text="A valid friend ID is required")

        pool = self.request.app["db"]._get_pool()
        try:
            await FriendsModel.add_friend(pool, user_id, friend_id)
        except ValueError as exc:
            context = await self._page_context(user_id, error=str(exc))
            return aiohttp_jinja2.render_template(
                "friends.html", self.request, context, status=400
            )
        except asyncpg.UniqueViolationError:
            context = await self._page_context(
                user_id, error="Этот пользователь уже добавлен в друзья."
            )
            return aiohttp_jinja2.render_template(
                "friends.html", self.request, context, status=409
            )
        except asyncpg.ForeignKeyViolationError:
            raise web.HTTPNotFound(text="User not found")

        raise web.HTTPFound(location=self.request.app.router["friends"].url_for())
