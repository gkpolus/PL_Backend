from rest_framework import serializers

from tickets.models import TicketCalculationQuantityOfMaterials, TicketTender, SelectionAnalog, TicketWholesalePrices, \
    TicketOptPriceItem, TicketsCost, TicketOptPriceList, TicketFileTicketCalculationQuantityOfMaterials, \
    TicketFileTicketTender, TicketFileSelectionAnalog, TicketFileTicketWholesalePrices, TicketFileOptPriceItem, \
    TicketsCostFile, TicketFileTicketAll, TicketAll, TicketFileTicketOptPriceList


# 🔹 Базовый файловый сериалайзер (один на каждый тип)
class TicketCalculationQuantityOfMaterialsFileSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    class Meta:
        model = TicketFileTicketCalculationQuantityOfMaterials
        fields = ['id', 'file', 'uploaded_at', 'name']
    def get_name(self, obj):
        return obj.file.name.split('/')[-1]


class TicketFileTicketAllSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    class Meta:
        model = TicketFileTicketAll
        fields = ['id', 'file', 'uploaded_at', 'name']
    def get_name(self, obj):
        return obj.file.name.split('/')[-1]


class TicketTenderFileSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    class Meta:
        model = TicketFileTicketTender
        fields = ['id', 'file', 'uploaded_at', 'name']
    def get_name(self, obj):
        return obj.file.name.split('/')[-1]

class SelectionAnalogFileSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    class Meta:
        model = TicketFileSelectionAnalog
        fields = ['id', 'file', 'uploaded_at', 'name']

    def get_name(self, obj):
        return obj.file.name.split('/')[-1]
class TicketWholesalePricesFileSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    class Meta:
        model = TicketFileTicketWholesalePrices
        fields = ['id', 'file', 'uploaded_at', 'name']
    def get_name(self, obj):
        return obj.file.name.split('/')[-1]

class TicketOptPriceItemFileSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    class Meta:
        model = TicketFileOptPriceItem
        fields = ['id', 'file', 'uploaded_at', 'name']
    def get_name(self, obj):
        return obj.file.name.split('/')[-1]

class TicketsCostFileSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    class Meta:
        model = TicketsCostFile
        fields = ['id', 'file', 'uploaded_at', 'name']
    def get_name(self, obj):
        return obj.file.name.split('/')[-1]

class TicketOptPriceListFileSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    class Meta:
        model = TicketFileTicketOptPriceList
        fields = ['id', 'file', 'uploaded_at', 'name']
    def get_name(self, obj):
        return obj.file.name.split('/')[-1]
class TicketCalculationQuantityOfMaterialsSerializer(serializers.ModelSerializer):
    creation_date = serializers.DateTimeField(format='%Y-%m-%d %H:%M', required=False)
    files = TicketCalculationQuantityOfMaterialsFileSerializer(many=True, read_only=True)
    class Meta:
        model = TicketCalculationQuantityOfMaterials
        fields = '__all__'


class TicketTenderSerializer(serializers.ModelSerializer):
    creation_date = serializers.DateTimeField(format='%Y-%m-%d %H:%M', required=False)
    files = TicketTenderFileSerializer(many=True, read_only=True)
    class Meta:
        model = TicketTender
        fields = '__all__'


class SelectionAnalogSerializer(serializers.ModelSerializer):
    creation_date = serializers.DateTimeField(format='%Y-%m-%d %H:%M', required=False)
    files = SelectionAnalogFileSerializer(many=True, read_only=True)
    class Meta:
        model = SelectionAnalog
        fields = '__all__'



class TicketWholesalePricesSerializer(serializers.ModelSerializer):
    creation_date = serializers.DateTimeField(format='%Y-%m-%d %H:%M', required=False)
    files = TicketWholesalePricesFileSerializer(many=True, read_only=True)
    class Meta:
        model = TicketWholesalePrices
        fields = '__all__'


class TicketOptPriceItemSerializer(serializers.ModelSerializer):
    creation_date = serializers.DateTimeField(format='%Y-%m-%d %H:%M', required=False)
    files = TicketOptPriceItemFileSerializer(many=True, read_only=True)
    class Meta:
        model = TicketOptPriceItem
        fields = '__all__'



class TicketsCostSerializer(serializers.ModelSerializer):
    creation_date = serializers.DateTimeField(format='%Y-%m-%d %H:%M', required=False)
    files = TicketsCostFileSerializer(many=True, read_only=True)
    class Meta:
        model = TicketsCost
        fields = '__all__'



class TicketOptPriceListSerializer(serializers.ModelSerializer):
    creation_date = serializers.DateTimeField(format='%Y-%m-%d %H:%M', required=False)
    files = TicketOptPriceListFileSerializer(many=True, read_only=True)
    class Meta:
        model = TicketOptPriceList
        fields = '__all__'


class TicketAllSerializer(serializers.ModelSerializer):
    creation_date = serializers.DateTimeField(format='%Y-%m-%d %H:%M', required=False)
    files = TicketFileTicketAllSerializer(many=True, read_only=True)
    class Meta:
        model = TicketAll
        fields = '__all__'
