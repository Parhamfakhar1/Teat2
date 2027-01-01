from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.users.api.serializers.reference_serializer import (
    CityReferenceSerializer,
    CityReferenceQuerySerializer,
    InterestReferenceSerializer,
    ProvinceReferenceSerializer,
)
from apps.users.models import City, Interest, Province


@extend_schema(
    summary="List cities",
    parameters=[OpenApiParameter("province_id", type=int, required=False, description="Limit cities to one province.")],
    responses={200: CityReferenceSerializer(many=True)},
    tags=["References"],
)
@api_view(["GET"])
@permission_classes([AllowAny])
def list_cities(request):
    query = CityReferenceQuerySerializer(data=request.query_params)
    if not query.is_valid():
        return Response({"errors": query.errors}, status=status.HTTP_400_BAD_REQUEST)
    cities = City.objects.select_related("province").all()
    province_id = query.validated_data.get("province_id")
    if province_id is not None:
        cities = cities.filter(province_id=province_id)
    return Response(CityReferenceSerializer(cities, many=True).data)


@extend_schema(summary="List provinces", responses={200: ProvinceReferenceSerializer(many=True)}, tags=["References"])
@api_view(["GET"])
@permission_classes([AllowAny])
def list_provinces(request):
    return Response(ProvinceReferenceSerializer(Province.objects.all(), many=True).data)


@extend_schema(summary="List interests", responses={200: InterestReferenceSerializer(many=True)}, tags=["References"])
@api_view(["GET"])
@permission_classes([AllowAny])
def list_interests(request):
    return Response(InterestReferenceSerializer(Interest.objects.all(), many=True).data)
