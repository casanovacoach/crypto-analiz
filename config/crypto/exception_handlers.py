from rest_framework.response import Response
from rest_framework.views import exception_handler

from .exceptions import (
    ProviderConfigurationError,
    ProviderUnavailableError,
    UnknownSymbolError,
)


def watchlist_exception_handler(exc, context):
    if isinstance(exc, UnknownSymbolError):
        return Response({"symbol": [str(exc)]}, status=400)

    if isinstance(exc, ProviderConfigurationError):
        return Response({"detail": "Ошибка настройки сервера"}, status=500)

    if isinstance(exc, ProviderUnavailableError):
        return Response({"detail": "Биржа временно недоступна"}, status=503)

    return exception_handler(exc, context)
