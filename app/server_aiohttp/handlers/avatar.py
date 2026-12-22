import asyncio
import uuid
from pathlib import Path

from aiohttp import web
from aiohttp_session import get_session

from models.user import UserModel


MAX_AVATAR_SIZE = 5 * 1024 * 1024
CHUNK_SIZE = 64 * 1024
ALLOWED_IMAGES = {
    "image/jpeg": (".jpg", lambda data: data.startswith(b"\xff\xd8\xff")),
    "image/png": (".png", lambda data: data.startswith(b"\x89PNG\r\n\x1a\n")),
    "image/gif": (".gif", lambda data: data.startswith((b"GIF87a", b"GIF89a"))),
    "image/webp": (".webp", lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"),
}


class AvatarUploadView(web.View):
    """Accept an authenticated user's image and persist its public URL."""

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

        if self.request.content_type != "multipart/form-data":
            raise web.HTTPUnsupportedMediaType(text="Expected multipart/form-data")

        reader = await self.request.multipart()
        upload = None
        while True:
            part = await reader.next()
            if part is None:
                break
            if part.name == "avatar" and part.filename:
                upload = part
                break

        if upload is None:
            raise web.HTTPBadRequest(text="Choose an avatar image")

        image_type = upload.headers.get("Content-Type", "").lower()
        image_info = ALLOWED_IMAGES.get(image_type)
        if image_info is None:
            raise web.HTTPUnsupportedMediaType(text="Only JPEG, PNG, GIF and WebP images are supported")

        extension, signature_check = image_info
        content = bytearray()
        while True:
            chunk = await upload.read_chunk(size=CHUNK_SIZE)
            if not chunk:
                break
            content.extend(chunk)
            if len(content) > MAX_AVATAR_SIZE:
                raise web.HTTPRequestEntityTooLarge(
                    max_size=MAX_AVATAR_SIZE,
                    actual_size=len(content),
                )

        if not content or not signature_check(bytes(content[:12])):
            raise web.HTTPBadRequest(text="The uploaded file is not a valid image")

        static_dir = Path(self.request.app["static_dir"])
        avatar_dir = static_dir / "avatars"
        await asyncio.to_thread(avatar_dir.mkdir, parents=True, exist_ok=True)

        filename = f"{uuid.uuid4()}{extension}"
        destination = avatar_dir / filename
        temporary = avatar_dir / f".{filename}.tmp"
        avatar_url = f"/static/avatars/{filename}"

        try:
            await asyncio.to_thread(temporary.write_bytes, bytes(content))
            await asyncio.to_thread(temporary.replace, destination)
            updated_user = await UserModel.update_avatar_url(
                self.request.app["db"]._get_pool(), user_id, avatar_url
            )
            if updated_user is None:
                raise web.HTTPNotFound(text="User not found")
        except Exception:
            await asyncio.to_thread(destination.unlink, missing_ok=True)
            await asyncio.to_thread(temporary.unlink, missing_ok=True)
            raise

        raise web.HTTPFound(location=self.request.app.router["profile"].url_for())
