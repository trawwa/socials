import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import aiohttp_jinja2
import jinja2
from aiohttp import FormData, web
from aiohttp.test_utils import TestClient, TestServer
from aiohttp_session import get_session, setup

from app.server_aiohttp.routes.base import setup_routes
from models.user import UserModel
from utils.session import create_session_storage


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24


class Acquire:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class AvatarUploadIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.static_dir = Path(self.temp_dir.name) / "static"
        self.static_dir.mkdir()
        self.pool = object()
        self.db = type("DB", (), {"_get_pool": lambda _self: self.pool})()
        self.app = web.Application(client_max_size=6 * 1024 * 1024)
        self.app["db"] = self.db
        self.app["static_dir"] = self.static_dir
        self.app.router.add_static("/static/", path=self.static_dir, name="static")
        setup(self.app, create_session_storage("avatar-test-secret", environment="test"))
        aiohttp_jinja2.setup(
            self.app,
            loader=jinja2.FileSystemLoader(
                str(Path(__file__).resolve().parents[1] / "templates")
            ),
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
        self.temp_dir.cleanup()

    async def test_authenticated_user_can_upload_png_and_receive_profile_redirect(self):
        await self.client.get("/test-seed")
        with patch(
            "app.server_aiohttp.handlers.avatar.UserModel.update_avatar_url",
            new=AsyncMock(return_value={"id": 42}),
        ) as update_avatar:
            form = FormData()
            form.add_field(
                "avatar", PNG_BYTES, filename="../../avatar.png", content_type="image/png"
            )
            response = await self.client.post(
                "/profile/avatar", data=form, allow_redirects=False
            )

        self.assertEqual(response.status, 302)
        self.assertEqual(response.headers["Location"], "/profile")
        update_avatar.assert_awaited_once()
        args = update_avatar.await_args.args
        self.assertIs(args[0], self.pool)
        self.assertEqual(args[1], 42)
        avatar_url = args[2]
        self.assertRegex(avatar_url, r"^/static/avatars/[0-9a-f-]{36}\.png$")
        stored_file = self.static_dir / avatar_url.removeprefix("/static/")
        self.assertEqual(stored_file.read_bytes(), PNG_BYTES)

        static_response = await self.client.get(avatar_url)
        self.assertEqual(static_response.status, 200)
        self.assertEqual(await static_response.read(), PNG_BYTES)

    async def test_upload_requires_authentication(self):
        form = FormData()
        form.add_field("avatar", PNG_BYTES, filename="avatar.png", content_type="image/png")
        response = await self.client.post("/profile/avatar", data=form)
        self.assertEqual(response.status, 401)

    async def test_upload_rejects_non_image_payload(self):
        await self.client.get("/test-seed")
        form = FormData()
        form.add_field(
            "avatar", b"not an image", filename="avatar.png", content_type="image/png"
        )
        response = await self.client.post("/profile/avatar", data=form)
        self.assertEqual(response.status, 400)

    async def test_profile_requires_authentication(self):
        response = await self.client.get("/profile", allow_redirects=False)
        self.assertEqual(response.status, 302)
        self.assertEqual(response.headers["Location"], "/login")


class UserAvatarPersistenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_update_avatar_url_uses_parameterized_update(self):
        connection = AsyncMock()
        connection.fetchrow.return_value = {"id": 42, "avatar_url": "/static/avatars/a.png"}
        pool = type("Pool", (), {"acquire": lambda _self: Acquire(connection)})()

        result = await UserModel.update_avatar_url(
            pool, 42, "/static/avatars/a.png"
        )

        self.assertEqual(result["id"], 42)
        query, avatar_url, user_id = connection.fetchrow.await_args.args
        self.assertIn("UPDATE users", query)
        self.assertIn("SET avatar_url = $1", query)
        self.assertEqual((avatar_url, user_id), ("/static/avatars/a.png", 42))

    async def test_update_avatar_url_rejects_external_paths(self):
        with self.assertRaises(ValueError):
            await UserModel.update_avatar_url(
                object(), 42, "https://example.test/avatar.png"
            )


if __name__ == "__main__":
    unittest.main()
