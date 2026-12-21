from rest_framework import serializers

from accounts.models import User
from accounts.serializers import HelperBriefSerializer
from chat.media import media_link

from .models import Location, Task, TaskAssignment, TaskEvent


class AssignmentSerializer(serializers.ModelSerializer):
    helper = HelperBriefSerializer(read_only=True)

    class Meta:
        model = TaskAssignment
        fields = ["id", "helper", "assigned_at", "responded_at", "response", "rejection_reason"]


class TaskEventSerializer(serializers.ModelSerializer):
    actor = HelperBriefSerializer(read_only=True)

    class Meta:
        model = TaskEvent
        fields = ["id", "actor", "from_status", "to_status", "created_at"]


class LocationBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = ["id", "name"]


class LocationSerializer(serializers.ModelSerializer):
    """Full view for the admin: who is the place admin of each place."""

    admin = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.PLACE_ADMIN, is_active=True), required=False, allow_null=True
    )
    admin_name = serializers.CharField(source="admin.display_name", read_only=True, default=None)
    managers = serializers.SerializerMethodField()

    class Meta:
        model = Location
        fields = ["id", "name", "admin", "admin_name", "managers", "is_active"]
        read_only_fields = ["is_active"]

    def get_managers(self, obj):
        return obj.admin.team.filter(is_active=True, role=User.Role.MANAGER).count() if obj.admin_id else 0

    def validate_admin(self, admin):
        if admin is not None:
            other = Location.objects.filter(admin=admin).exclude(pk=getattr(self.instance, "pk", None)).first()
            if other:
                raise serializers.ValidationError(f"{admin.display_name} already runs {other.name}. One place admin runs one place.")
        return admin


class TaskSerializer(serializers.ModelSerializer):
    manager = HelperBriefSerializer(read_only=True)
    place_name = serializers.SerializerMethodField()
    created_by = HelperBriefSerializer(read_only=True)
    assigned_to = HelperBriefSerializer(read_only=True)
    rejection_reason = serializers.SerializerMethodField()
    start_photo = serializers.SerializerMethodField()
    end_photo = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "id", "title", "description", "priority", "status", "manager", "place_name",
            "created_by", "assigned_to", "pickup_location",
            "dropoff_location", "pickup", "dropoff", "require_photo_proof", "due_at",
            "created_at", "accepted_at", "started_at", "completed_at", "rejection_reason",
            "start_photo", "end_photo",
        ]

    def get_place_name(self, obj):
        place = obj.manager.place if obj.manager_id else None
        return place.name if place else None

    def get_rejection_reason(self, obj):
        if obj.status != Task.Status.REJECTED:
            return ""
        last = obj.assignments.filter(response=TaskAssignment.Response.REJECTED).last()
        return last.rejection_reason if last else ""

    def _tagged(self, obj, tag):
        """Latest photo the helper tagged start/end. Views prefetch `tagged_photos` for lists."""
        photos = getattr(obj, "tagged_photos", None)
        if photos is None:
            photos = obj.messages.filter(kind="photo").exclude(tag="").order_by("created_at")
        found = [m for m in photos if m.tag == tag]
        if not found:
            return None
        m = found[-1]
        return {"id": m.id, "file_url": media_link(m), "created_at": serializers.DateTimeField().to_representation(m.created_at)}

    def get_start_photo(self, obj):
        return self._tagged(obj, "start")

    def get_end_photo(self, obj):
        return self._tagged(obj, "end")


class TaskDetailSerializer(TaskSerializer):
    assignments = AssignmentSerializer(many=True, read_only=True)
    events = TaskEventSerializer(many=True, read_only=True)

    class Meta(TaskSerializer.Meta):
        fields = TaskSerializer.Meta.fields + ["assignments", "events"]


class TaskCreateSerializer(serializers.ModelSerializer):
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.HELPER)
    )
    pickup = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True), required=False, allow_null=True
    )
    dropoff = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True), required=False, allow_null=True
    )

    class Meta:
        model = Task
        fields = [
            "title", "description", "priority", "assigned_to", "pickup_location",
            "dropoff_location", "pickup", "dropoff", "require_photo_proof", "due_at",
        ]


class RejectSerializer(serializers.Serializer):
    reason = serializers.CharField(allow_blank=True, required=False, default="")


class ReassignSerializer(serializers.Serializer):
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.HELPER)
    )
