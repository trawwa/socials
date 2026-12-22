import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import aiohttp_jinja2
import jinja2
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from aiohttp_session import get_session, setup

from app.server_aiohttp.handlers.base import session_context_processor
from app.server_aiohttp.routes.base import setup_routes
from models.message import MessageModel
from utils.session import create_session_storage


class Acquire:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class MessageModelTests(unittest.IsolatedAsyncioTestCase):
    async def test_send_message_uses_parameterized_insert(self):
        connection = AsyncMock()
        connection.fetchrow.return_value = {
            "id": 1, "sender_id": 10, "recipient_id": 20, "text": "Hello"
        }
        pool = type("Pool", (), {"acquire": lambda _self: Acquire(connection)})()

        result = await MessageModel.send_message(pool, 10, 20, "  Hello  ")

        query, sender_id, recipient_id, text = connection.fetchrow.await_args.args
        self.assertIn("INSERT INTO messages (sender_id, recipient_id, text)", query)
        self.assertEqual((sender_id, recipient_id, text), (10, 20, "Hello"))
        self.assertEqual(result["id"], 1)

    async def test_get_inbox_joins_sender_and_filters_recipient(self):
        connection = AsyncMock()
        connection.fetch.return_value = [{"id": 1, "sender_email": "sender@example.test"}]
        pool = type("Pool", (), {"acquire": lambda _self: Acquire(connection)})()

        messages = await MessageModel.get_inbox(pool, 20)

        query, user_id, limit = connection.fetch.await_args.args
        self.assertIn("JOIN users u ON u.id = m.sender_id", query)
        self.assertIn("u.avatar_url AS sender_avatar_url", query)
        self.assertIn("WHERE m.recipient_id = $1", query)
        self.assertEqual((user_id, limit), (20, 100))
        self.assertEqual(messages[0]["id"], 1)

    async def test_get_outbox_joins_recipient_and_filters_sender(self):
        connection = AsyncMock()
        connection.fetch.return_value = [{"id": 2, "recipient_email": "recipient@example.test"}]
        pool = type("Pool", (), {"acquire": lambda _self: Acquire(connection)})()

        messages = await MessageModel.get_outbox(pool, 10)

        query, user_id, limit = connection.fetch.await_args.args
        self.assertIn("JOIN users u ON u.id = m.recipient_id", query)
        self.assertIn("u.avatar_url AS recipient_avatar_url", query)
        self.assertIn("WHERE m.sender_id = $1", query)
        self.assertEqual((user_id, limit), (10, 100))
        self.assertEqual(messages[0]["id"], 2)

    async def test_send_message_rejects_self_empty_and_oversized_text(self):
        with self.assertRaises(ValueError):
            await MessageModel.send_message(object(), 10, 10, "Hi")
        with self.assertRaises(ValueError):
            await MessageModel.send_message(object(), 10, 20, "   ")
        with self.assertRaises(ValueError):
            await MessageModel.send_message(object(), 10, 20, "x" * 5001)
        with self.assertRaises(ValueError):
            await MessageModel.get_inbox(object(), True)


class MessageHTTPIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.pool = object()
        self.db = type("DB", (), {"_get_pool": lambda _self: self.pool})()
        self.app = web.Application()
        self.app["db"] = self.db
        setup(self.app, create_session_storage("messages-test-secret", environment="test"))
        self.user_lookup_patch = patch(
            "app.server_aiohttp.handlers.base.UserModel.get_by_id",
            new=AsyncMock(return_value={
                "id": 10, "email": "sender@example.test",
                "first_name": "Иван", "last_name": "Иванов",
            }),
        )
        self.user_lookup_patch.start()
        templates = Path(__file__).resolve().parents[1] / "templates"
        aiohttp_jinja2.setup(
            self.app,
            loader=jinja2.FileSystemLoader(str(templates)),
            context_processors=[session_context_processor],
        )
        setup_routes(self.app)

        async def seed_session(request):
            session = await get_session(request)
            session["user_id"] = 10
            return web.Response(text="ok")

        self.app.router.add_get("/test-seed", seed_session)
        self.client = TestClient(TestServer(self.app))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        self.user_lookup_patch.stop()

    async def test_anonymous_user_cannot_view_messages(self):
        response = await self.client.get("/messages")
        self.assertEqual(response.status, 401)

    async def test_authenticated_user_sees_inbox_outbox_and_compose_form(self):
        await self.client.get("/test-seed")
        with patch(
            "app.server_aiohttp.handlers.messages.MessageModel.get_inbox",
            new=AsyncMock(return_value=[{
                "id": 1, "text": "Привет", "sender_email": "sender@example.test",
                "sender_first_name": "Пётр", "sender_last_name": "Петров",
                "created_at": __import__("datetime").datetime(2026, 12, 22),
            }]),
        ), patch(
            "app.server_aiohttp.handlers.messages.MessageModel.get_outbox",
            new=AsyncMock(return_value=[]),
        ), patch(
            "app.server_aiohttp.handlers.messages.FriendsModel.get_friends",
            new=AsyncMock(return_value=[{
                "id": 20, "email": "friend@example.test",
                "first_name": "Друг", "last_name": "Тестов",
            }]),
        ):
            response = await self.client.get("/messages?box=inbox")

        self.assertEqual(response.status, 200)
        body = await response.text()
        self.assertIn("Входящие", body)
        self.assertIn("Исходящие", body)
        self.assertIn("Привет", body)
        self.assertIn('name="recipient_id" value="20"', body)
        self.assertIn('name="text"', body)

    async def test_send_message_uses_authenticated_sender_and_redirects(self):
        await self.client.get("/test-seed")
        with patch(
            "app.server_aiohttp.handlers.messages.MessageModel.send_message",
            new=AsyncMock(return_value={"id": 1}),
        ) as send_message:
            response = await self.client.post(
                "/messages",
                data={"recipient_id": "20", "text": "Hello", "sender_id": "999"},
                allow_redirects=False,
            )

        self.assertEqual(response.status, 302)
        self.assertEqual(response.headers["Location"], "/messages?box=outbox")
        send_message.assert_awaited_once_with(self.pool, 10, 20, "Hello")

    async def test_self_message_is_rejected(self):
        await self.client.get("/test-seed")
        with patch(
            "app.server_aiohttp.handlers.messages.MessageModel.get_inbox",
            new=AsyncMock(return_value=[]),
        ), patch(
            "app.server_aiohttp.handlers.messages.MessageModel.get_outbox",
            new=AsyncMock(return_value=[]),
        ), patch(
            "app.server_aiohttp.handlers.messages.FriendsModel.get_friends",
            new=AsyncMock(return_value=[]),
        ), patch(
            "app.server_aiohttp.handlers.messages.MessageModel.send_message",
            new=AsyncMock(),
        ) as send_message:
            response = await self.client.post(
                "/messages", data={"recipient_id": "10", "text": "Hello"}
            )

        self.assertEqual(response.status, 400)
        self.assertIn("самому себе", await response.text())
        send_message.assert_not_awaited()

    async def test_invalid_mailbox_is_rejected(self):
        await self.client.get("/test-seed")
        response = await self.client.get("/messages?box=archive")
        self.assertEqual(response.status, 400)


if __name__ == "__main__":
    unittest.main()
