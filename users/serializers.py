from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from .models import CustomUser, Code, Company, Bank, Permission, UserRole, PermissionType, Page


class VerificationCodeSerializer(serializers.Serializer):
    code = serializers.CharField(required=True)

    class Meta:
        model = Code
        fields = '__all__'

class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])

    class Meta:
        model = CustomUser
        fields = '__all__'

    def create(self, validated_data):
        user = CustomUser(**validated_data)
        user.set_password(validated_data['password'])
        user.save()
        return user


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = '__all__'


class BankSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bank
        fields = '__all__'


class UserPermissionsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ['page__name', 'permission_type__name']

class CustomUserSerializer(serializers.ModelSerializer):
    user_company = CompanySerializer(many=True, read_only=True)
    user_bank = BankSerializer(many=True, read_only=True)
    permissions = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()
    totp_enabled = serializers.SerializerMethodField()
    class Meta:
        model = CustomUser
        fields = '__all__'

    def get_permissions(self, obj):
        permissions = {}

        # Предварительная выборка прав и ролей
        custom_permissions = obj.profile.custom_permissions.prefetch_related('page', 'permission_type')
        roles = obj.profile.roles.prefetch_related('permissions__page', 'permissions__permission_type')

        # 1. Сначала личные права (высший приоритет)
        for perm in custom_permissions:
            if perm.page.name not in permissions:
                permissions[perm.page.name] = []
            permissions[perm.page.name].append(perm.permission_type.name)
        # 2. Добавляем права из ролей (если таких прав ещё нет)
        for role in roles:
            for perm in role.permissions.all():
                if perm.page.name not in permissions:
                    permissions[perm.page.name] = []
                if perm.permission_type.name not in permissions[perm.page.name]:
                    permissions[perm.page.name].append(perm.permission_type.name)
        return permissions

    def get_roles(self, obj):
        roles = []
        # Получаем роли пользователя
        for role in obj.profile.roles.all():
            roles.append({"id": role.id,"name": role.name, })  # Предполагаем, что у роли есть поле 'name'
        return roles

    def get_totp_enabled(self, obj):
        totp = getattr(obj, 'totp', None)
        return bool(totp and totp.is_confirmed)


class UserUpdateSerializer(serializers.ModelSerializer):
    type = serializers.ChoiceField(choices=[('individual', 'Физическое лицо'), ('company', 'Юридическое лицо')])  # Оставляем 'type'
    class Meta:
        model = CustomUser
        fields = ['email', 'password', 'type']  # Оставляем 'type'
        extra_kwargs = {
            'password': {'write_only': True}
        }
    def update(self, instance, validated_data):
        instance.email = validated_data.get('email', instance.email)
        password = validated_data.get('password', None)
        if password:
            instance.set_password(password)
        user_type = validated_data.get('type', None)  # Оставляем 'type'
        if user_type:
            instance.type = user_type  # Оставляем 'type'
        instance.save()
        return instance


from rest_framework import serializers
class VerifyCodeSerializer(serializers.Serializer):
    code = serializers.CharField(required=True)
    phone = serializers.CharField(required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)

    def validate(self, attrs):
        phone = (attrs.get('phone') or '').strip()
        email = (attrs.get('email') or '').strip().lower()
        if not phone and not email:
            raise serializers.ValidationError('Укажите телефон или email.')
        if phone and email:
            raise serializers.ValidationError('Укажите только телефон или email.')
        attrs['phone'] = phone or None
        attrs['email'] = email or None
        return attrs


from .models import Permission, UserPermission, GroupPermission

class PermissionTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PermissionType
        fields = ['id', 'name', 'title']

class PageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Page
        fields = ['id', 'name', 'title']

class PermissionSerializer(serializers.ModelSerializer):
    page = PageSerializer()
    permission_type = PermissionTypeSerializer()
    class Meta:
        model = Permission
        fields = '__all__'

class PermissionCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ['page', 'permission_type']

class UserPermissionSerializer(serializers.ModelSerializer):
    permissions = PermissionSerializer(many=True, read_only=True)

    class Meta:
        model = UserPermission
        fields = '__all__'


class UserRoleSerializer(serializers.ModelSerializer):
    permissions = PermissionSerializer(many=True, read_only=True)

    class Meta:
        model = UserRole
        fields = ['id', 'name', 'permissions']


class UserRoleCreateUpdateSerializer(serializers.ModelSerializer):
    permissions = serializers.ListField(
        child=serializers.DictField(),
        write_only=True,
        required=False
    )

    class Meta:
        model = UserRole
        fields = ['name', 'permissions']

    def create(self, validated_data):
        permissions_data = validated_data.pop('permissions', [])
        role = UserRole.objects.create(**validated_data)

        for perm_data in permissions_data:
            perm, _ = Permission.objects.get_or_create(
                page_id=perm_data['page'],
                permission_type_id=perm_data['permission_type']
            )
            role.permissions.add(perm)

        return role

    def update(self, instance, validated_data):
        permissions_data = validated_data.pop('permissions', None)
        instance.name = validated_data.get('name', instance.name)
        instance.save()

        if permissions_data is not None:
            instance.permissions.clear()
            for perm_data in permissions_data:
                perm, _ = Permission.objects.get_or_create(
                    page_id=perm_data['page'],
                    permission_type_id=perm_data['permission_type']
                )
                instance.permissions.add(perm)

        return instance



class GroupPermissionSerializer(serializers.ModelSerializer):
    permission = PermissionSerializer()

    class Meta:
        model = GroupPermission
        fields = '__all__'


class UserRoleSerializer(serializers.ModelSerializer):
    permissions = PermissionSerializer(many=True)
    class Meta:
        model = UserRole
        fields = '__all__'

    def create(self, validated_data):
        permissions_data = validated_data.pop('permissions', [])
        role = UserRole.objects.create(**validated_data)

        # Создаем Permission объекты и добавляем их к роли
        for perm_data in permissions_data:
            perm, created = Permission.objects.get_or_create(
                page_id=perm_data['page'],
                permission_type_id=perm_data['permission_type']
            )
            role.permissions.add(perm)

        return role