MAX_MESSAGE_LENGTH = 5000


class MessageModel:
    """Persistence operations for private user-to-user messages."""

    @staticmethod
    def _validate_user_id(user_id, field_name="user ID"):
        if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError(f"A valid {field_name} is required")

    @staticmethod
    async def send_message(db_pool, sender_id, recipient_id, text):
        """Persist a message and return its public fields."""
        MessageModel._validate_user_id(sender_id, "sender ID")
        MessageModel._validate_user_id(recipient_id, "recipient ID")
        if sender_id == recipient_id:
            raise ValueError("You cannot send a message to yourself")
        if not isinstance(text, str):
            raise ValueError("Message text must be text")

        normalized_text = text.strip()
        if not normalized_text:
            raise ValueError("Message cannot be empty")
        if len(normalized_text) > MAX_MESSAGE_LENGTH:
            raise ValueError(
                f"Message cannot exceed {MAX_MESSAGE_LENGTH} characters"
            )

        async with db_pool.acquire() as connection:
            return await connection.fetchrow(
                """
                INSERT INTO messages (sender_id, recipient_id, text)
                VALUES ($1, $2, $3)
                RETURNING id, sender_id, recipient_id, text, created_at
                """,
                sender_id,
                recipient_id,
                normalized_text,
            )

    @staticmethod
    async def get_inbox(db_pool, user_id, limit=100):
        """Return newest received messages with sender display names."""
        MessageModel._validate_user_id(user_id)
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Message limit must be a positive integer")

        async with db_pool.acquire() as connection:
            rows = await connection.fetch(
                """
                SELECT m.id, m.sender_id, m.recipient_id, m.text, m.created_at,
                       u.first_name AS sender_first_name,
                       u.last_name AS sender_last_name,
                       u.email AS sender_email,
                       u.avatar_url AS sender_avatar_url
                FROM messages m
                JOIN users u ON u.id = m.sender_id
                WHERE m.recipient_id = $1
                ORDER BY m.created_at DESC, m.id DESC
                LIMIT $2
                """,
                user_id,
                limit,
            )
            return [dict(row) for row in rows]

    @staticmethod
    async def get_outbox(db_pool, user_id, limit=100):
        """Return newest sent messages with recipient display names."""
        MessageModel._validate_user_id(user_id)
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Message limit must be a positive integer")

        async with db_pool.acquire() as connection:
            rows = await connection.fetch(
                """
                SELECT m.id, m.sender_id, m.recipient_id, m.text, m.created_at,
                       u.first_name AS recipient_first_name,
                       u.last_name AS recipient_last_name,
                       u.email AS recipient_email,
                       u.avatar_url AS recipient_avatar_url
                FROM messages m
                JOIN users u ON u.id = m.recipient_id
                WHERE m.sender_id = $1
                ORDER BY m.created_at DESC, m.id DESC
                LIMIT $2
                """,
                user_id,
                limit,
            )
            return [dict(row) for row in rows]
