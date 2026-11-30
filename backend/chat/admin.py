from django.contrib import admin

from .models import Conversation, Feedback, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    fields = ("role", "content", "not_found", "model", "created_at")
    readonly_fields = fields
    can_delete = False


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("title", "workspace", "user", "updated_at")
    search_fields = ("title", "user__email", "workspace__name")
    inlines = (MessageInline,)


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("message", "rating", "comment", "updated_at")
    list_filter = ("rating",)
