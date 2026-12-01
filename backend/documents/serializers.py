from rest_framework import serializers

from .models import Document
from .validators import clean_title, validate_upload


class DocumentSerializer(serializers.ModelSerializer):
    uploaded_by = serializers.EmailField(source="uploaded_by.email", read_only=True, default=None)
    file = serializers.FileField(write_only=True)
    title = serializers.CharField(max_length=255, required=False, allow_blank=True)
    chunk_count = serializers.SerializerMethodField()
    is_busy = serializers.BooleanField(read_only=True)

    class Meta:
        model = Document
        fields = (
            "id",
            "title",
            "file",
            "file_type",
            "size_bytes",
            "status",
            "error",
            "page_count",
            "chunk_count",
            "is_busy",
            "uploaded_by",
            "created_at",
            "processed_at",
        )
        read_only_fields = (
            "id",
            "file_type",
            "size_bytes",
            "status",
            "error",
            "page_count",
            "created_at",
            "processed_at",
        )

    def get_chunk_count(self, obj):
        annotated = getattr(obj, "chunk_count", None)
        return annotated if annotated is not None else obj.chunks.count()

    def validate_file(self, upload):
        self._file_type = validate_upload(upload)
        return upload

    def validate_title(self, value):
        return value.strip()

    def create(self, validated_data):
        upload = validated_data["file"]
        validated_data["title"] = validated_data.get("title") or clean_title(upload.name)
        validated_data["file_type"] = self._file_type
        validated_data["size_bytes"] = upload.size
        return super().create(validated_data)


class DocumentUpdateSerializer(serializers.ModelSerializer):
    """Only the title can be changed after upload."""

    class Meta:
        model = Document
        fields = ("title",)

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title cannot be blank.")
        return value
