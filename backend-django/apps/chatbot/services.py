import logging

from django.conf import settings
from django.db import transaction

from apps.chatbot.prompts import SYSTEM_PROMPT
from apps.chatbot.providers import get_provider
from apps.chatbot.repositories import ChatRepository

logger = logging.getLogger(__name__)


class ChatService:
    @staticmethod
    def reply(user, message: str):
        history = ChatRepository.recent(user, settings.CHATBOT_HISTORY_LIMIT)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages += [{"role": m.role, "content": m.content} for m in history]
        messages.append({"role": "user", "content": message})

        # Call the model first and only store the exchange if it succeeds, so a failure leaves no orphan message.
        # The call happens outside any transaction, so a slow model never holds a database transaction open.
        answer = get_provider().chat(messages)
        with transaction.atomic():
            saved = ChatRepository.add_pair(user, message, answer)
        logger.info("Chat reply for user id=%s (history=%d messages)", user.pk, len(history))
        return saved
