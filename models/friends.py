import asyncpg


class FriendsModel:
    """Persistence operations for directed user friendship relationships."""

    @staticmethod
    async def get_users(db_pool, user_id, search=None):
        """Return every other user and whether the current user follows them."""
        if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("A valid user ID is required")
        if search is not None:
            if not isinstance(search, str):
                raise ValueError("Search query must be text")
            search = search.strip()
            if len(search) > 100:
                raise ValueError("Search query cannot exceed 100 characters")
            search = search or None

        async with db_pool.acquire() as connection:
            rows = await connection.fetch(
                """
                SELECT u.id, u.first_name, u.last_name, u.email, u.avatar_url,
                       (f.friend_id IS NOT NULL) AS is_friend
                FROM users u
                LEFT JOIN friends f
                    ON f.user_id = $1 AND f.friend_id = u.id
                WHERE u.id <> $1
                  AND (
                    $2::TEXT IS NULL
                    OR concat_ws(' ', u.first_name, u.last_name, u.email)
                       ILIKE '%' || $2 || '%'
                  )
                ORDER BY u.first_name NULLS LAST, u.last_name NULLS LAST, u.id
                """,
                user_id,
                search,
            )
            return [dict(row) for row in rows]

    @staticmethod
    async def get_friends(db_pool, user_id):
        """Return the current user's friends with their public profile fields."""
        if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("A valid user ID is required")

        async with db_pool.acquire() as connection:
            rows = await connection.fetch(
                """
                SELECT u.id, u.first_name, u.last_name, u.email, u.avatar_url
                FROM friends f
                JOIN users u ON u.id = f.friend_id
                WHERE f.user_id = $1
                ORDER BY u.first_name NULLS LAST, u.last_name NULLS LAST, u.id
                """,
                user_id,
            )
            return [dict(row) for row in rows]

    @staticmethod
    async def add_friend(db_pool, user_id, friend_id):
        """Create a directed friendship; duplicate pairs are rejected by the PK."""
        for value in (user_id, friend_id):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError("Valid user IDs are required")
        if user_id == friend_id:
            raise ValueError("You cannot add yourself as a friend")

        async with db_pool.acquire() as connection:
            return await connection.fetchrow(
                """
                INSERT INTO friends (user_id, friend_id)
                VALUES ($1, $2)
                RETURNING user_id, friend_id
                """,
                user_id,
                friend_id,
            )
