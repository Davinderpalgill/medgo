from django.db import transaction
from django.db.models import Prefetch, Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from accounts.models import User
from common.permissions import IsAdmin
from chat.models import Message
from chat.serializers import MessageCreateSerializer, MessageSerializer
from chat.services import publish_message
from notifications.models import Notification as N
from notifications.services import notify

from . import services
from .models import Location, Task
from .serializers import (
    LocationBriefSerializer, LocationSerializer, ReassignSerializer, RejectSerializer,
    TaskCreateSerializer, TaskDetailSerializer, TaskSerializer,
)


class TaskViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    def get_queryset(self):
        tagged = Prefetch(
            "messages",
            queryset=Message.objects.filter(kind=Message.Kind.PHOTO).exclude(tag="").order_by("created_at"),
            to_attr="tagged_photos",
        )
        qs = services.visible_tasks(self.request.user).prefetch_related(tagged)
        params = self.request.query_params
        if params.get("place"):  # tasks going from or to this place
            qs = qs.filter(Q(pickup_id=params["place"]) | Q(dropoff_id=params["place"]))
        for field in ("status", "priority", "assigned_to", "manager"):
            value = params.get(field)
            if value:
                qs = qs.filter(**{f"{field}_id" if field in ("assigned_to", "manager") else field: value})
        return qs

    def get_serializer_class(self):
        if self.action == "create":
            return TaskCreateSerializer
        if self.action == "retrieve":
            return TaskDetailSerializer
        return TaskSerializer

    def create(self, request, *args, **kwargs):
        serializer = TaskCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        helper = data.pop("assigned_to")
        task = services.create_task(request.user, helper, **data)
        return Response(TaskSerializer(task).data, status=status.HTTP_201_CREATED)

    def _result(self, task):
        return Response(TaskSerializer(task).data)

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        self.get_object()
        return self._result(services.accept(pk, request.user))

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        self.get_object()
        serializer = RejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self._result(services.reject(pk, request.user, serializer.validated_data["reason"]))

    @action(detail=True, methods=["post"])
    def reassign(self, request, pk=None):
        self.get_object()
        serializer = ReassignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self._result(
            services.reassign(pk, request.user, serializer.validated_data["assigned_to"])
        )

    @action(
        detail=True, methods=["get", "post"], url_path="messages",
        parser_classes=[JSONParser, MultiPartParser, FormParser],
    )
    def messages(self, request, pk=None):
        task = self.get_object()
        if request.method == "GET":
            qs = task.messages.select_related("sender")
            return Response(MessageSerializer(qs, many=True).data)

        serializer = MessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        tag = data.get("tag", "")
        if tag:
            if request.user.id != task.assigned_to_id:
                raise PermissionDenied("Only the assigned helper can send a Start or End photo.")
            if tag == "start" and task.status != Task.Status.ACCEPTED:
                raise ValidationError({"detail": (
                    "This task has already been started." if task.status in (Task.Status.IN_PROGRESS, Task.Status.COMPLETED)
                    else "Accept the task before sending the Start photo.")})
            if tag == "end" and task.status != Task.Status.IN_PROGRESS:
                raise ValidationError({"detail": (
                    "This task is already completed." if task.status == Task.Status.COMPLETED
                    else "Send the Start photo first.")})
        # A Start photo starts the task and an End photo completes it: the photo and the status
        # change succeed or fail together, and nothing else moves a task along.
        with transaction.atomic():
            message = Message.objects.create(
                task=task, sender=request.user, kind=data["kind"], body=data.get("body", ""),
                file=data.get("file") or "", duration_sec=data.get("duration_sec"), tag=tag,
            )
            publish_message(message)  # before the "started/completed" line so the chat reads in order
            if tag == "start":
                services.start(task.id, request.user)
            elif tag == "end":
                services.complete(task.id, request.user)
        if not tag:  # a tagged photo already notifies "started"/"completed"
            recipients = (
                services._owners(task, exclude=request.user) if request.user.id == task.assigned_to_id
                else [task.assigned_to]
            )
            label = {"voice": "a voice note", "photo": "a photo"}.get(message.kind, "a message")
            for person in recipients:
                if person.id != request.user.id:
                    notify(person, N.Type.MESSAGE, task, f"{request.user.display_name} sent {label}: {task.title}")
        return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)


class LocationViewSet(viewsets.ModelViewSet):
    """Places. Only the admin adds, renames or removes them and chooses each place's one place admin.
    Everyone signed in can read the list (tasks are picked up from and dropped at places);
    `?mine=1` returns just the place a place admin runs or a manager / floor person belongs to."""

    def get_serializer_class(self):
        return LocationSerializer if self.request.user.role == User.Role.ADMIN else LocationBriefSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdmin()]

    def get_queryset(self):
        qs = Location.objects.filter(is_active=True).select_related("admin").order_by("name")
        user = self.request.user
        if self.request.query_params.get("mine") and user.role != User.Role.ADMIN:
            place = user.place
            return qs.filter(pk=place.pk) if place else qs.none()
        return qs

    def perform_destroy(self, instance):
        instance.is_active = False  # tasks keep pointing at it
        instance.admin = None
        instance.save(update_fields=["is_active", "admin"])
