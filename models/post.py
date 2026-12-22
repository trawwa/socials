MAX_POST_LENGTH = 5000


class PostModel:
    """Persistence operations for user-authored text posts."""

    @staticmethod
    async def create_post(db_pool, user_id, message):
        """Create a post for a user and return its public fields."""
        if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("A valid user ID is required")
        if not isinstance(message, str):
            raise ValueError("Post message must be text")

        normalized_message = message.strip()
        if not normalized_message:
            raise ValueError("Post message cannot be empty")
        if len(normalized_message) > MAX_POST_LENGTH:
            raise ValueError(f"Post message cannot exceed {MAX_POST_LENGTH} characters")

        async with db_pool.acquire() as connection:
            return await connection.fetchrow(
                """
                INSERT INTO posts (user_id, message)
                VALUES ($1, $2)
                RETURNING id, user_id, message, created_at
                """,
                user_id,
                normalized_message,
            )

    @staticmethod
    async def get_posts_by_user(db_pool, user_id, limit=20):
        """Return a user's newest posts with the author's display name."""
        if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("A valid user ID is required")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Post limit must be a positive integer")

        async with db_pool.acquire() as connection:
            rows = await connection.fetch(
                """
                SELECT p.id, p.message, p.created_at, u.first_name, u.last_name,
                       u.avatar_url AS avatar_url
                FROM posts p
                JOIN users u ON p.user_id = u.id
                WHERE p.user_id = $1
                ORDER BY p.created_at DESC, p.id DESC
                LIMIT $2
                """,
                user_id,
                limit,
            )
            return [dict(row) for row in rows]
