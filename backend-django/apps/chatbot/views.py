from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.chatbot.providers import ProviderUnavailable
from apps.chatbot.repositories import ChatRepository
from apps.chatbot.serializers import ChatMessageSerializer, ChatRequestSerializer
from apps.chatbot.services import ChatService


class AssistantUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "The assistant is not available right now."
    default_code = "assistant_unavailable"


class ChatView(APIView):
    @extend_schema(request=ChatRequestSerializer, responses=ChatMessageSerializer, tags=["chatbot"], summary="Ask the assistant")
    def post(self, request):
        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            reply = ChatService.reply(request.user, serializer.validated_data["message"])
        except ProviderUnavailable as exc:
            raise AssistantUnavailable(str(exc))
        return Response(ChatMessageSerializer(reply).data)


class ChatHistoryView(APIView):
    @extend_schema(responses=ChatMessageSerializer(many=True), tags=["chatbot"], summary="My recent chat history")
    def get(self, request):
        return Response(ChatMessageSerializer(ChatRepository.recent(request.user, 50), many=True).data)

    @extend_schema(responses={204: None}, tags=["chatbot"], summary="Clear my chat history")
    def delete(self, request):
        ChatRepository.clear(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
