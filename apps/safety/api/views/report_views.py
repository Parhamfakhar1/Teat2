from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.safety.api.serializers.report_serializer import CreateReportSerializer, ReportCreatedResponseSerializer
from apps.safety.models import Report


@extend_schema(
    summary="Report a user",
    request=CreateReportSerializer,
    responses={201: ReportCreatedResponseSerializer, 400: OpenApiResponse(description="Invalid report data."), 401: OpenApiResponse(description="Authentication required.")},
    tags=["Safety"],
)
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_report(request):
    serializer = CreateReportSerializer(data=request.data, context={"request": request})
    if not serializer.is_valid():
        return Response({"errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
    report = Report.objects.create(reporter=request.user, **serializer.validated_data)
    return Response(
        {"message": "Report submitted successfully.", "report_id": report.pk},
        status=status.HTTP_201_CREATED,
    )
