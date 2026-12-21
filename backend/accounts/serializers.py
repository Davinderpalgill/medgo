from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import APIException
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from django.contrib.auth.tokens import default_token_generator
from rest_framework_simplejwt.tokens import RefreshToken

from tasks.models import Location

from .hierarchy import team_is_active
from .models import StaffRole, User


class StaffRoleSerializer(serializers.ModelSerializer):
    people = serializers.IntegerField(source="users.count", read_only=True)

    class Meta:
        model = StaffRole
        fields = ["id", "name", "people"]


class UserSerializer(serializers.ModelSerializer):
    """A person and where they sit: floor staff report to a manager, managers to a place admin."""

    display_name = serializers.CharField(read_only=True)
    staff_role_name = serializers.CharField(source="staff_role.name", read_only=True, default=None)
    parent = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_active=True), required=False, allow_null=True
    )
    parent_name = serializers.CharField(source="parent.display_name", read_only=True, default=None)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, required=False)
    has_password = serializers.SerializerMethodField()
    place = serializers.SerializerMethodField()
    # Admin only: which place a new place admin is put in charge of.
    place_id = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True), write_only=True, required=False,
        source="assign_place",
    )
    team_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "username", "first_name", "last_name", "display_name", "email",
            "role", "staff_role", "staff_role_name", "phone", "parent", "parent_name",
            "place", "place_id", "team_count", "is_available", "is_active", "password", "has_password",
        ]
        read_only_fields = ["username"]  # the email is the sign-in name; username is kept internally

    def get_has_password(self, obj):
        return obj.has_usable_password()

    def get_place(self, obj):
        place = obj.place
        return {"id": place.id, "name": place.name} if place else None

    def get_team_count(self, obj):
        return sum(1 for member in obj.team.all() if member.is_active)

    def validate_email(self, value):
        value = value.strip().lower()
        taken = User.objects.filter(email__iexact=value)
        if self.instance:
            taken = taken.exclude(pk=self.instance.pk)
        if taken.exists():
            raise serializers.ValidationError("Someone already uses this email.")
        return value

    def validate(self, attrs):
        person = self.instance
        role = attrs.get("role", person.role if person else User.Role.HELPER)
        parent = attrs["parent"] if "parent" in attrs else (person.parent if person else None)
        staff_role = attrs.get("staff_role", person.staff_role if person else None)
        place = attrs.get("assign_place")

        if person and role != person.role and team_is_active(person):
            raise serializers.ValidationError({"role": "Move the people who report to them elsewhere first."})

        if role in (User.Role.ADMIN, User.Role.PLACE_ADMIN):
            attrs["parent"] = None
        elif role == User.Role.MANAGER:
            if parent is None or parent.role != User.Role.PLACE_ADMIN:
                raise serializers.ValidationError({"parent": "A manager reports to a place admin."})
        else:
            if parent is None or parent.role != User.Role.MANAGER:
                raise serializers.ValidationError({"parent": "Floor staff report to a manager."})
            if staff_role is None:
                raise serializers.ValidationError({"staff_role": "Choose a role such as Helper or Courier."})
        if role != User.Role.HELPER:
            attrs["staff_role"] = None

        if role == User.Role.PLACE_ADMIN:
            if place is None and not (person and person.role == role):
                raise serializers.ValidationError({"place_id": "Choose the place they will run."})
            if place is not None and place.admin_id and (person is None or place.admin_id != person.pk):
                raise serializers.ValidationError(
                    {"place_id": f"{place.name} already has a place admin ({place.admin.display_name})."}
                )
        else:
            attrs.pop("assign_place", None)

        if "password" in attrs:
            validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        place = validated_data.pop("assign_place", None)
        user = User(username=validated_data["email"], **validated_data)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()  # they choose their own with the setup link
        user.save()
        if place is not None:
            place.admin = user
            place.save(update_fields=["admin"])
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        place = validated_data.pop("assign_place", None)
        for key, value in validated_data.items():
            setattr(instance, key, value)
        if password:
            instance.set_password(password)
        instance.save()
        if instance.role != User.Role.PLACE_ADMIN:
            Location.objects.filter(admin=instance).update(admin=None)  # only place admins run places
        elif place is not None and place.admin_id != instance.pk:
            Location.objects.filter(admin=instance).update(admin=None)
            place.admin = instance
            place.save(update_fields=["admin"])
        return instance


class HelperBriefSerializer(serializers.ModelSerializer):
    """Compact user representation embedded in tasks and messages."""

    display_name = serializers.CharField(read_only=True)
    staff_role_name = serializers.CharField(source="staff_role.name", read_only=True, default=None)

    class Meta:
        model = User
        fields = ["id", "username", "display_name", "role", "staff_role_name"]


class PasswordNotSet(APIException):
    status_code = 400
    default_detail = {"detail": "You have not set a password yet. Use the setup link you were sent.",
                      "code": "password_not_set"}


class MedGoTokenSerializer(TokenObtainPairSerializer):
    """Sign in with email + password."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields[self.username_field].required = False
        self.fields["email"] = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs.pop("email").strip()
        person = User.objects.filter(email__iexact=email, is_active=True).first()
        if person and not person.has_usable_password():
            raise PasswordNotSet()
        attrs[self.username_field] = person.username if person else email
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class SetPasswordSerializer(serializers.Serializer):
    """First sign-in: email + the setup code from the invite + the password they choose."""

    email = serializers.CharField()
    code = serializers.CharField()
    password = serializers.CharField()

    def validate(self, attrs):
        person = User.objects.filter(email__iexact=attrs["email"].strip(), is_active=True).first()
        if not person or not default_token_generator.check_token(person, attrs["code"].strip()):
            raise serializers.ValidationError(
                {"detail": "This setup link is wrong or has expired. Ask for a new one."}
            )
        try:
            validate_password(attrs["password"], person)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        attrs["person"] = person
        return attrs

    def save(self):
        person = self.validated_data["person"]
        person.set_password(self.validated_data["password"])
        person.save(update_fields=["password"])
        refresh = RefreshToken.for_user(person)
        return {"refresh": str(refresh), "access": str(refresh.access_token),
                "user": UserSerializer(person).data}
