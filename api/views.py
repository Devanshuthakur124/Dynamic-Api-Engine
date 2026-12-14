"""Django REST Framework views and dashboard view for Dynamic API Engine."""

from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from extractor.exceptions import ExtractionError
from extractor.models import ExtractionRecord
from extractor.services import extract_website_data

from .serializers import (
    ExtractionDetailSerializer,
    ExtractionSummarySerializer,
    ExtractRequestSerializer,
)


def get_started_view(request):
    """Render the Dynamic API Engine Get Started landing page."""
    return render(request, 'get_started.html')


@ensure_csrf_cookie
def dashboard_view(request):
    """Render the interactive Dynamic API Engine dashboard."""
    return render(request, 'dashboard.html')


class ExtractAPIView(APIView):
    """POST /api/extract/ - Submit a URL for AI/browser-powered extraction."""

    throttle_scope = 'extract'

    def post(self, request, *args, **kwargs):
        serializer = ExtractRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    'status': 'failed',
                    'error_code': 'validation_error',
                    'detail': 'Invalid request payload.',
                    'errors': serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        url = serializer.validated_data['url']
        force_refresh = serializer.validated_data['force_refresh']

        try:
            record, is_cached = extract_website_data(url, force_refresh=force_refresh)
        except ExtractionError as exc:
            return Response(
                {
                    'status': 'failed',
                    'error_code': exc.code,
                    'detail': str(exc),
                },
                status=exc.http_status,
            )

        detail_data = ExtractionDetailSerializer(record, context={'request': request}).data
        detail_data['cached'] = is_cached
        return Response(
            detail_data,
            status=status.HTTP_200_OK if is_cached else status.HTTP_201_CREATED,
        )


class ExtractionListAPIView(generics.ListAPIView):
    """GET /api/extractions/ - Retrieve extraction history."""

    queryset = ExtractionRecord.objects.all()
    serializer_class = ExtractionSummarySerializer


class ExtractionDetailAPIView(generics.RetrieveDestroyAPIView):
    """GET / DELETE /api/extractions/{id}/ - Retrieve extracted JSON or delete record."""

    queryset = ExtractionRecord.objects.all()
    serializer_class = ExtractionDetailSerializer
    lookup_field = 'id'
