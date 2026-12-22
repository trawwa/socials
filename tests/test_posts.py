import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

import aiohttp_jinja2
import jinja2
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from aiohttp_session import get_session, setup

from app.server_aiohttp.handlers.base import session_context_processor
from app.server_aiohttp.routes.base import setup_routes
from models.post import PostModel
from utils.session import create_session_storage


class Acquire:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class PostModelTests(unittest.IsolatedAsyncioTestCase):
    async def test_create_post_trims_message_and_uses_parameterized_insert(self):
        connection = AsyncMock()
        connection.fetchrow.return_value = {
            "id": 9, "user_id": 42, "message": "Hello", "created_at": datetime.now(timezone.utc)
        }
        pool = type("Pool", (), {"acquire": lambda _self: Acquire(connection)})()

        result = await PostModel.create_post(pool, 42, "  Hello  ")

        self.assertEqual(result["id"], 9)
        query, user_id, message = connection.fetchrow.await_args.args
        self.assertIn("INSERT INTO posts", query)
        self.assertEqual((user_id, message), (42, "Hello"))

    async def test_create_post_rejects_empty_or_oversized_message(self):
        with self.assertRaises(ValueError):
            await PostModel.create_post(object(), 42, "   ")
        with self.assertRaises(ValueError):
            await PostModel.create_post(object(), 42, "x" * 5001)

    async def test_get_posts_by_user_joins_users_and_orders_newest_first(self):
        connection = AsyncMock()
        connection.fetch.return_value = [
            {"id": 2, "message": "new", "first_name": "A", "last_name": "B"},
            {"id": 1, "message": "old", "first_name": "A", "last_name": "B"},
        ]
        pool = type("Pool", (), {"acquire": lambda _self: Acquire(connection)})()

        posts = await PostModel.get_posts_by_user(pool, 42, limit=20)

        query, user_id, limit = connection.fetch.await_args.args
        self.assertIn("JOIN users u ON p.user_id = u.id", query)
        self.assertIn("u.avatar_url AS avatar_url", query)
        self.assertIn("WHERE p.user_id = $1", query)
        self.assertIn("ORDER BY p.created_at DESC", query)
        self.assertEqual((user_id, limit), (42, 20))
        self.assertEqual([post["id"] for post in posts], [2, 1])

    async def test_get_posts_rejects_invalid_limit(self):
        with self.assertRaises(ValueError):
            await PostModel.get_posts_by_user(object(), 42, limit=0)


class PostHTTPIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.pool = object()
        self.db = type("DB", (), {"_get_pool": lambda _self: self.pool})()
        self.app = web.Application()
        self.app["db"] = self.db
        setup(self.app, create_session_storage("posts-test-secret", environment="test"))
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

    async def test_anonymous_user_cannot_create_post(self):
        response = await self.client.post("/posts", data={"message": "Hello"})
        self.assertEqual(response.status, 401)

    async def test_authenticated_user_can_create_post(self):
        await self.client.get("/test-seed")
        with patch(
            "app.server_aiohttp.handlers.posts.PostModel.create_post",
            new=AsyncMock(return_value={"id": 1}),
        ) as create_post:
            response = await self.client.post(
                "/posts", data={"message": "  Hello world  "}, allow_redirects=False
            )

        self.assertEqual(response.status, 302)
        self.assertEqual(response.headers["Location"], "/")
        create_post.assert_awaited_once_with(self.pool, 42, "Hello world")

    async def test_empty_post_is_rejected(self):
        await self.client.get("/test-seed")
        response = await self.client.post("/posts", data={"message": "   "})
        self.assertEqual(response.status, 400)

    async def test_index_renders_personal_wall_for_authenticated_user(self):
        await self.client.get("/test-seed")
        created_at = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)
        with patch(
            "app.server_aiohttp.handlers.base.UserModel.get_by_id",
            new=AsyncMock(return_value={
                "id": 42, "email": "person@example.test",
                "first_name": "Иван", "last_name": "Иванов",
            }),
        ), patch(
            "app.server_aiohttp.handlers.base.PostModel.get_posts_by_user",
            new=AsyncMock(return_value=[{
                "id": 7, "message": "Мой первый пост", "created_at": created_at,
                "first_name": "Иван", "last_name": "Иванов",
            }]),
        ):
            response = await self.client.get("/")

        self.assertEqual(response.status, 200)
        body = await response.text()
        self.assertIn("Мой первый пост", body)
        self.assertIn("Иван", body)
        self.assertIn("Моя стена", body)


if __name__ == "__main__":
    unittest.main()
