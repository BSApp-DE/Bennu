"""Schemas des Benachrichtigungssystems (Issue #209/#211).

Das Update-Schema enthält nur die Felder, die der Bot braucht; alles Weitere (auch unbekannte
Update-Typen) wird von Pydantic ignoriert. Es werden bewusst keine Personenfelder (Name,
Username, Telefonnummer) modelliert.
"""
from datetime import datetime

from ninja import Schema


class TelegramChat(Schema):
    id: int
    type: str = ''


class TelegramMessage(Schema):
    chat: TelegramChat
    text: str | None = None


class TelegramCallbackQuery(Schema):
    id: str
    data: str | None = None
    message: TelegramMessage | None = None


class TelegramMemberStatus(Schema):
    status: str


class TelegramMyChatMember(Schema):
    chat: TelegramChat
    new_chat_member: TelegramMemberStatus


class TelegramUpdate(Schema):
    update_id: int
    message: TelegramMessage | None = None
    callback_query: TelegramCallbackQuery | None = None
    my_chat_member: TelegramMyChatMember | None = None


class WebhookResponse(Schema):
    ok: bool = True


class TelegramLinkStatusSchema(Schema):
    linked: bool
    bot_username: str | None = None


class TelegramLinkRequestSchema(Schema):
    current_password: str


class TelegramLinkTokenSchema(Schema):
    token: str
    deep_link: str
    expires_at: datetime
