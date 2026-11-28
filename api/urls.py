"""URL routing for the Dynamic API Engine REST endpoints."""

from django.urls import path
from .views import (
    ExtractAPIView,
    ExtractionDetailAPIView,
    ExtractionListAPIView,
)

app_name = 'api'

urlpatterns = [
    path('extract/', ExtractAPIView.as_view(), name='extract'),
    path('extractions/', ExtractionListAPIView.as_view(), name='extraction-list'),
    path('extractions/<uuid:id>/', ExtractionDetailAPIView.as_view(), name='extraction-detail'),
]
