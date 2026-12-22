from app.server_aiohttp.handlers.auth import LoginView, LogoutView, SignupView
from app.server_aiohttp.handlers.avatar import AvatarUploadView
from app.server_aiohttp.handlers.base import IndexView
from app.server_aiohttp.handlers.friends import FriendsView
from app.server_aiohttp.handlers.messages import MessageView
from app.server_aiohttp.handlers.posts import PostCreateView
from app.server_aiohttp.handlers.profile import ProfileView


def setup_routes(app):
    """Register the application's HTTP views in one place."""
    app.router.add_view("/", IndexView, name="index")
    app.router.add_view("/login", LoginView, name="login")
    app.router.add_view("/logout", LogoutView, name="logout")
    app.router.add_view("/signup", SignupView, name="signup")
    app.router.add_view("/profile", ProfileView, name="profile")
    app.router.add_view("/profile/avatar", AvatarUploadView, name="avatar_upload")
    app.router.add_view("/posts", PostCreateView, name="post_create")
    app.router.add_view("/friends", FriendsView, name="friends")
    app.router.add_view("/messages", MessageView, name="messages")
