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
from models.friends import FriendsModel
from utils.session import create_session_storage


class Acquire:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FriendsModelTests(unittest.IsolatedAsyncioTestCase):
    async def test_get_users_excludes_current_user_and_marks_friends(self):
        connection = AsyncMock()
        connection.fetch.return_value = [
            {"id": 2, "email": "friend@example.test", "is_friend": True}
        ]
        pool = type("Pool", (), {"acquire": lambda _self: Acquire(connection)})()

        users = await FriendsModel.get_users(pool, 1, search="friend")

        query, user_id, search = connection.fetch.await_args.args
        self.assertIn("LEFT JOIN friends", query)
        self.assertIn("u.id <> $1", query)
        self.assertIn("ILIKE", query)
        self.assertEqual((user_id, search), (1, "friend"))
        self.assertTrue(users[0]["is_friend"])

    async def test_get_friends_joins_users(self):
        connection = AsyncMock()
        connection.fetch.return_value = [{"id": 2, "email": "friend@example.test"}]
        pool = type("Pool", (), {"acquire": lambda _self: Acquire(connection)})()

        friends = await FriendsModel.get_friends(pool, 1)

        query, user_id = connection.fetch.await_args.args
        self.assertIn("JOIN users u ON u.id = f.friend_id", query)
        self.assertIn("WHERE f.user_id = $1", query)
        self.assertEqual(user_id, 1)
        self.assertEqual(friends[0]["id"], 2)

    async def test_add_friend_uses_parameterized_insert(self):
        connection = AsyncMock()
        connection.fetchrow.return_value = {"user_id": 1, "friend_id": 2}
        pool = type("Pool", (), {"acquire": lambda _self: Acquire(connection)})()

        result = await FriendsModel.add_friend(pool, 1, 2)

        query, user_id, friend_id = connection.fetchrow.await_args.args
        self.assertIn("INSERT INTO friends (user_id, friend_id)", query)
        self.assertEqual((user_id, friend_id), (1, 2))
        self.assertEqual(result["friend_id"], 2)

    async def test_add_friend_rejects_self_and_invalid_ids_before_database_access(self):
        with self.assertRaises(ValueError):
            await FriendsModel.add_friend(object(), 1, 1)
        with self.assertRaises(ValueError):
            await FriendsModel.add_friend(object(), 0, 2)
        with self.assertRaises(ValueError):
            await FriendsModel.get_users(object(), True)


class FriendsHTTPIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.pool = object()
        self.db = type("DB", (), {"_get_pool": lambda _self: self.pool})()
        self.app = web.Application()
        self.app["db"] = self.db
        setup(self.app, create_session_storage("friends-test-secret", environment="test"))
        self.user_lookup_patch = patch(
            "app.server_aiohttp.handlers.base.UserModel.get_by_id",
            new=AsyncMock(return_value={
                "id": 42, "email": "person@example.test",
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
            session["user_id"] = 42
            return web.Response(text="ok")

        self.app.router.add_get("/test-seed", seed_session)
        self.client = TestClient(TestServer(self.app))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        self.user_lookup_patch.stop()

    async def test_anonymous_user_cannot_view_friends(self):
        response = await self.client.get("/friends")
        self.assertEqual(response.status, 401)

    async def test_authenticated_user_sees_users_and_friends(self):
        await self.client.get("/test-seed")
        with patch(
            "app.server_aiohttp.handlers.friends.FriendsModel.get_users",
            new=AsyncMock(return_value=[{
                "id": 7, "email": "other@example.test", "is_friend": False,
                "first_name": "Пётр", "last_name": "Петров",
            }]),
        ), patch(
            "app.server_aiohttp.handlers.friends.FriendsModel.get_friends",
            new=AsyncMock(return_value=[]),
        ):
            response = await self.client.get("/friends?q=other")

        self.assertEqual(response.status, 200)
        body = await response.text()
        self.assertIn("Пётр", body)
        self.assertIn("Добавить в друзья", body)
        self.assertIn('value="other"', body)

    async def test_add_friend_uses_session_user_and_redirects(self):
        await self.client.get("/test-seed")
        with patch(
            "app.server_aiohttp.handlers.friends.FriendsModel.add_friend",
            new=AsyncMock(return_value={"user_id": 42, "friend_id": 7}),
        ) as add_friend, patch(
            "app.server_aiohttp.handlers.friends.FriendsModel.get_users",
            new=AsyncMock(return_value=[]),
        ), patch(
            "app.server_aiohttp.handlers.friends.FriendsModel.get_friends",
            new=AsyncMock(return_value=[]),
        ):
            response = await self.client.post(
                "/friends", data={"friend_id": "7", "user_id": "999"},
                allow_redirects=False,
            )

        self.assertEqual(response.status, 302)
        self.assertEqual(response.headers["Location"], "/friends")
        add_friend.assert_awaited_once_with(self.pool, 42, 7)


    async def test_self_add_is_rejected_without_database_write(self):
        await self.client.get("/test-seed")
        with patch(
            "app.server_aiohttp.handlers.friends.FriendsModel.add_friend",
            new=AsyncMock(side_effect=ValueError("You cannot add yourself as a friend")),
        ) as add_friend, patch(
            "app.server_aiohttp.handlers.friends.FriendsModel.get_users",
            new=AsyncMock(return_value=[]),
        ), patch(
            "app.server_aiohttp.handlers.friends.FriendsModel.get_friends",
            new=AsyncMock(return_value=[]),
        ):
            response = await self.client.post("/friends", data={"friend_id": "42"})

        self.assertEqual(response.status, 400)
        self.assertIn("You cannot add yourself", await response.text())
        add_friend.assert_awaited_once_with(self.pool, 42, 42)

    async def test_duplicate_friend_is_reported_as_conflict(self):
        import asyncpg

        await self.client.get("/test-seed")
        with patch(
            "app.server_aiohttp.handlers.friends.FriendsModel.add_friend",
            new=AsyncMock(side_effect=asyncpg.UniqueViolationError("duplicate")),
        ), patch(
            "app.server_aiohttp.handlers.friends.FriendsModel.get_users",
            new=AsyncMock(return_value=[]),
        ), patch(
            "app.server_aiohttp.handlers.friends.FriendsModel.get_friends",
            new=AsyncMock(return_value=[]),
        ):
            response = await self.client.post("/friends", data={"friend_id": "7"})

        self.assertEqual(response.status, 409)
        self.assertIn("уже добавлен в друзья", await response.text())

    async def test_invalid_friend_id_is_rejected(self):
        await self.client.get("/test-seed")
        response = await self.client.post("/friends", data={"friend_id": "not-an-id"})
        self.assertEqual(response.status, 400)


if __name__ == "__main__":
    unittest.main()
