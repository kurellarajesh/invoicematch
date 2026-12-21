from apps.chatbot.models import ChatMessage


class ChatRepository:
    @staticmethod
    def recent(user, limit: int) -> list:
        """The last `limit` messages, oldest first."""
        rows = list(ChatMessage.objects.filter(user=user).order_by("-id")[:limit])
        return list(reversed(rows))

    @staticmethod
    def add_pair(user, user_text: str, assistant_text: str) -> ChatMessage:
        ChatMessage.objects.create(user=user, role=ChatMessage.Role.USER, content=user_text)
        return ChatMessage.objects.create(user=user, role=ChatMessage.Role.ASSISTANT, content=assistant_text)

    @staticmethod
    def clear(user) -> None:
        ChatMessage.objects.filter(user=user).delete()
