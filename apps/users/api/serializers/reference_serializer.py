from rest_framework import serializers

from apps.users.models import City, Interest, Province


class CityReferenceSerializer(serializers.ModelSerializer):
    province_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = City
        fields = ["id", "name", "province_id"]


class ProvinceReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Province
        fields = ["id", "name"]


class InterestReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Interest
        fields = ["id", "name"]


class CityReferenceQuerySerializer(serializers.Serializer):
    province_id = serializers.IntegerField(min_value=1, required=False)
