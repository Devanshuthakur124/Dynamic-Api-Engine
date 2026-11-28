"""DRF serializers for extraction requests and dynamic API responses."""

from rest_framework import serializers
from extractor.models import ExtractionRecord


class ExtractRequestSerializer(serializers.Serializer):
    """Validates incoming extraction requests."""

    url = serializers.CharField(max_length=2048, required=True, allow_blank=False)
    force_refresh = serializers.BooleanField(required=False, default=False)


class ExtractionSummarySerializer(serializers.ModelSerializer):
    """Compact representation used for extraction history lists."""

    api_endpoint = serializers.SerializerMethodField()
    api_url = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()

    class Meta:
        model = ExtractionRecord
        fields = [
            'id',
            'source_url',
            'final_url',
            'status',
            'title',
            'api_endpoint',
            'api_url',
            'execution_mode',
            'processing_time_ms',
            'error_code',
            'error_message',
            'created_at',
        ]

    def get_api_endpoint(self, obj: ExtractionRecord) -> str:
        return f'/api/extractions/{obj.id}/'

    def get_api_url(self, obj: ExtractionRecord) -> str:
        request = self.context.get('request')
        endpoint = self.get_api_endpoint(obj)
        return request.build_absolute_uri(endpoint) if request else endpoint

    def get_title(self, obj: ExtractionRecord) -> str:
        if isinstance(obj.data, dict):
            return obj.data.get('title', '')
        return ''


class ExtractionDetailSerializer(serializers.ModelSerializer):
    """Full dynamic API response for a single extracted webpage."""

    api_endpoint = serializers.SerializerMethodField()
    api_url = serializers.SerializerMethodField()

    class Meta:
        model = ExtractionRecord
        fields = [
            'id',
            'status',
            'source_url',
            'final_url',
            'http_status_code',
            'api_endpoint',
            'api_url',
            'execution_mode',
            'processing_time_ms',
            'created_at',
            'data',
            'agent_metadata',
            'error_code',
            'error_message',
        ]

    def get_api_endpoint(self, obj: ExtractionRecord) -> str:
        return f'/api/extractions/{obj.id}/'

    def get_api_url(self, obj: ExtractionRecord) -> str:
        request = self.context.get('request')
        endpoint = self.get_api_endpoint(obj)
        return request.build_absolute_uri(endpoint) if request else endpoint
