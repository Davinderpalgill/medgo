from django.db.models import ProtectedError, Q
from rest_framework import status, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.decorators import action
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from tasks.models import Location

from common.permissions import CanManagePeople, IsAdmin

from .invites import make_invite, send_invite
from . import hierarchy
from .models import StaffRole, User
from .serializers import (
    MedGoTokenSerializer, SetPasswordSerializer, StaffRoleSerializer,
    UserSerializer,
)


class LoginView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = MedGoTokenSerializer


class SetPasswordView(APIView):
    """First-time sign-in: choose a password using the setup code; returns tokens like login."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.save())


class MeView(RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class StaffRoleViewSet(viewsets.ModelViewSet):
    """The job titles people can be given (Helper, Courier, Wardboy ...). Only an admin edits them."""

    serializer_class = StaffRoleSerializer
    queryset = StaffRole.objects.all()

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdmin()]

    def destroy(self, request, *args, **kwargs):
        role = self.get_object()
        try:
            role.delete()
        except ProtectedError:
            raise ValidationError({"detail": f"{role.name} is still given to people. Change their role first."})
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserViewSet(viewsets.ModelViewSet):
    """People, scoped by the hierarchy.

    Admin: everyone; adds place admins (choosing their place), managers and floor staff.
    Place admin: their managers and those managers' staff; adds managers and floor staff.
    Manager: their own floor staff; adds floor staff.
    Removing a person deactivates them, so their history stays."""

    serializer_class = UserSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [CanManagePeople()]

    def get_queryset(self):
        user = self.request.user
        qs = hierarchy.visible_people(user).select_related(
            "staff_role", "parent", "parent__parent", "place_administered",
            "parent__place_administered", "parent__parent__place_administered",
        ).prefetch_related("team").order_by("username")
        params = self.request.query_params
        if user.role == User.Role.ADMIN:
            if not params.get("include_inactive"):
                qs = qs.filter(is_active=True)
        else:
            qs = qs.filter(is_active=True)
            if self.action == "list":
                qs = qs.exclude(pk=user.pk)
        for field in ("role", "staff_role", "parent"):
            if params.get(field):
                qs = qs.filter(**{field if field == "role" else f"{field}_id": params[field]})
        if params.get("place"):  # people belonging to one place (admin's filter)
            place = params["place"]
            qs = qs.filter(
                Q(place_administered=place) | Q(parent__place_administered=place)
                | Q(parent__parent__place_administered=place)
            )
        if params.get("search"):
            for word in params["search"].split():
                qs = qs.filter(Q(first_name__icontains=word) | Q(last_name__icontains=word) | Q(email__icontains=word))
        return qs

    def _scoped(self, request, creating):
        """Bend what a manager / place admin sent to what they are allowed to do."""
        data = dict(request.data.items())
        actor = request.user
        if actor.role == User.Role.MANAGER:
            for locked in ("role", "parent", "place_id"):
                data.pop(locked, None)
            if creating:
                data.update(role=User.Role.HELPER, parent=actor.id)
        elif actor.role == User.Role.PLACE_ADMIN:
            data.pop("place_id", None)
            if creating:
                if data.get("role") not in (User.Role.MANAGER, User.Role.HELPER):
                    raise ValidationError({"role": "Place admins add managers and floor staff."})
                if data["role"] == User.Role.MANAGER:
                    data["parent"] = actor.id
            else:
                data.pop("role", None)
        return data

    def _check_parent(self, actor, parent):
        """A manager's staff must report to them; a place admin's people to them or one of their managers."""
        if actor.role == User.Role.ADMIN or parent is None:
            return
        if parent.pk != actor.pk and parent.parent_id != actor.pk:
            raise PermissionDenied("That person is not in your team.")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=self._scoped(request, creating=True))
        serializer.is_valid(raise_exception=True)
        self._check_parent(request.user, serializer.validated_data.get("parent"))
        self.perform_create(serializer)
        data = dict(serializer.data)
        if not serializer.instance.has_usable_password():
            invite = make_invite(serializer.instance)
            send_invite(serializer.instance, invite)
            data.update(invite)  # shown once to whoever added them
        return Response(data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def invite(self, request, pk=None):
        """A fresh setup link, for someone who has not signed in yet or forgot their password."""
        person = self.get_object()
        invite = make_invite(person)
        send_invite(person, invite)
        return Response(invite)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        if instance.pk == request.user.pk and request.user.role != User.Role.ADMIN:
            raise PermissionDenied("Ask the person above you to change your details.")
        serializer = self.get_serializer(
            instance, data=self._scoped(request, creating=False), partial=partial
        )
        serializer.is_valid(raise_exception=True)
        self._check_parent(request.user, serializer.validated_data.get("parent"))
        self.perform_update(serializer)
        return Response(serializer.data)

    def perform_destroy(self, instance):
        if instance.pk == self.request.user.pk:
            raise ValidationError({"detail": "You cannot remove your own account."})
        if hierarchy.team_is_active(instance):
            raise ValidationError({"detail": "Move or remove the people who report to them first."})
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        Location.objects.filter(admin=instance).update(admin=None)  # the place needs a new admin
