import asyncio

import asyncpg
import aiohttp_jinja2
from aiohttp import web
from aiohttp_session import get_session

from models.friends import FriendsModel
from models.message import MAX_MESSAGE_LENGTH, MessageModel


class MessageView(web.View):
    """Display a user's Inbox/Outbox and send private messages."""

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

    async def _page_context(self, user_id, box="inbox", error=None):
        pool = self.request.app["db"]._get_pool()
        inbox, outbox, friends = await asyncio.gather(
            MessageModel.get_inbox(pool, user_id),
            MessageModel.get_outbox(pool, user_id),
            FriendsModel.get_friends(pool, user_id),
        )
        return {
            "inbox": inbox,
            "outbox": outbox,
            "friends": friends,
            "active_box": box,
            "error": error,
            "max_message_length": MAX_MESSAGE_LENGTH,
        }

    @aiohttp_jinja2.template("messages.html")
    async def get(self):
        user_id = await self._current_user_id()
        box = self.request.query.get("box", "inbox")
        if box not in ("inbox", "outbox"):
            raise web.HTTPBadRequest(text="Unknown mailbox")
        return await self._page_context(user_id, box=box)

    async def post(self):
        sender_id = await self._current_user_id()
        if self.request.content_type != "application/x-www-form-urlencoded":
            raise web.HTTPUnsupportedMediaType(
                text="Expected application/x-www-form-urlencoded"
            )

        data = await self.request.post()
        try:
            recipient_id = int(data.get("recipient_id", ""))
        except (TypeError, ValueError):
            raise web.HTTPBadRequest(text="A valid recipient ID is required")

        message_text = data.get("text", "")
        if not isinstance(message_text, str):
            raise web.HTTPBadRequest(text="Message text must be text")
        message_text = message_text.strip()
        if not message_text:
            raise web.HTTPBadRequest(text="Message cannot be empty")
        if len(message_text) > MAX_MESSAGE_LENGTH:
            raise web.HTTPRequestEntityTooLarge(
                max_size=MAX_MESSAGE_LENGTH,
                actual_size=len(message_text),
            )
        if recipient_id == sender_id:
            context = await self._page_context(
                sender_id, error="Нельзя отправить сообщение самому себе."
            )
            return aiohttp_jinja2.render_template(
                "messages.html", self.request, context, status=400
            )

        pool = self.request.app["db"]._get_pool()
        try:
            await MessageModel.send_message(
                pool, sender_id, recipient_id, message_text
            )
        except asyncpg.ForeignKeyViolationError:
            raise web.HTTPNotFound(text="Recipient not found")
        raise web.HTTPFound(
            location=self.request.app.router["messages"].url_for().with_query(
                box="outbox"
            )
        )
