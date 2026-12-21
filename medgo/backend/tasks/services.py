"""Task lifecycle rules. Views call these; they own validation, history, chat and notifications.

Flow: Assigned -> Accepted | Rejected; Accepted -> In progress -> Completed;
Rejected -> (their manager or place admin reassigns) -> Assigned.
"""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.hierarchy import assignable_staff, is_above
from accounts.models import User
from chat.services import post_system_message
from common.realtime import push_to_task
from notifications.models import Notification as N
from notifications.services import notify

from .models import Task, TaskAssignment, TaskEvent

S = Task.Status


def visible_tasks(user):
    """What each level of the hierarchy can see."""
    qs = Task.objects.select_related("created_by", "assigned_to", "manager", "manager__parent__place_administered")
    if user.role == User.Role.ADMIN:
        return qs
    if user.role == User.Role.PLACE_ADMIN:
        return qs.filter(manager__parent=user)  # every one of their managers' tasks
    if user.role == User.Role.MANAGER:
        return qs.filter(manager=user)  # only their own team's tasks
    return qs.filter(assigned_to=user)


def _record(task, actor, from_status, to_status, now):
    TaskEvent.objects.create(
        task=task, actor=actor, from_status=from_status, to_status=to_status, created_at=now
    )


def _broadcast(task):
    from .serializers import TaskSerializer

    push_to_task(task.id, "task.updated", TaskSerializer(task).data)


def _check_helper(creator, helper):
    if not assignable_staff(creator).filter(pk=helper.pk).exists():
        raise ValidationError({"assigned_to": "Pick someone from your own team."})


def _check_location(field, location):
    if location is not None and not location.is_active:
        raise ValidationError({field: "This place is no longer in use."})


def _owners(task, exclude=None):
    """Who is told about progress: whoever assigned it, and the manager whose team it is."""
    people = {task.created_by_id: task.created_by}
    if task.manager_id:
        people[task.manager_id] = task.manager
    people.pop(getattr(exclude, "id", None), None)
    return list(people.values())


def _notify_owners(task, type_, text, actor):
    for person in _owners(task, exclude=actor):
        notify(person, type_, task, text)


@transaction.atomic
def create_task(creator, helper, **fields):
    if creator.role not in (User.Role.PLACE_ADMIN, User.Role.MANAGER):
        raise PermissionDenied("Only a place admin or a manager can create tasks.")
    _check_helper(creator, helper)
    for field in ("pickup", "dropoff"):
        place = fields.get(field)
        _check_location(field, place)
        if place is not None and not fields.get(f"{field}_location"):
            fields[f"{field}_location"] = place.name
    now = timezone.now()
    task = Task.objects.create(
        manager_id=helper.parent_id, created_by=creator, assigned_to=helper,
        status=S.ASSIGNED, created_at=now, **fields,
    )
    TaskAssignment.objects.create(task=task, helper=helper, assigned_at=now)
    _record(task, creator, "", S.ASSIGNED, now)
    post_system_message(task, f"{creator.display_name} assigned this task to {helper.display_name}.")
    notify(helper, N.Type.ASSIGNED, task, f"New task: {task.title}")
    _broadcast(task)
    return task


def _lock(task_id):
    return Task.objects.select_for_update().get(pk=task_id)


def _require_helper(task, user):
    if user.role != User.Role.HELPER or task.assigned_to_id != user.id:
        raise PermissionDenied("Only the assigned helper can do this.")


def _require_status(task, *allowed):
    if task.status not in allowed:
        raise ValidationError(
            {"status": f"Task is '{task.status}'; expected {' or '.join(allowed)}."}
        )


def _current_assignment(task):
    return task.assignments.filter(response=TaskAssignment.Response.PENDING).last()


@transaction.atomic
def accept(task_id, user):
    task = _lock(task_id)
    _require_helper(task, user)
    _require_status(task, S.ASSIGNED)
    now = timezone.now()
    assignment = _current_assignment(task)
    assignment.response, assignment.responded_at = TaskAssignment.Response.ACCEPTED, now
    assignment.save(update_fields=["response", "responded_at"])
    task.status, task.accepted_at = S.ACCEPTED, now
    task.save(update_fields=["status", "accepted_at"])
    _record(task, user, S.ASSIGNED, S.ACCEPTED, now)
    post_system_message(task, f"{user.display_name} accepted the task.")
    _notify_owners(task, N.Type.ACCEPTED, f"{user.display_name} accepted: {task.title}", user)
    _broadcast(task)
    return task


@transaction.atomic
def reject(task_id, user, reason):
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "A reason is required when rejecting a task."})
    task = _lock(task_id)
    _require_helper(task, user)
    _require_status(task, S.ASSIGNED)
    now = timezone.now()
    assignment = _current_assignment(task)
    assignment.response, assignment.responded_at = TaskAssignment.Response.REJECTED, now
    assignment.rejection_reason = reason
    assignment.save(update_fields=["response", "responded_at", "rejection_reason"])
    task.status = S.REJECTED
    task.save(update_fields=["status"])
    _record(task, user, S.ASSIGNED, S.REJECTED, now)
    post_system_message(task, f"{user.display_name} rejected the task: {reason}")
    _notify_owners(task, N.Type.REJECTED, f"{user.display_name} rejected: {task.title}", user)
    _broadcast(task)
    return task


@transaction.atomic
def start(task_id, user):
    task = _lock(task_id)
    _require_helper(task, user)
    _require_status(task, S.ACCEPTED)
    now = timezone.now()
    task.status, task.started_at = S.IN_PROGRESS, now
    task.save(update_fields=["status", "started_at"])
    _record(task, user, S.ACCEPTED, S.IN_PROGRESS, now)
    post_system_message(task, f"{user.display_name} started the task.")
    _notify_owners(task, N.Type.STARTED, f"{user.display_name} started: {task.title}", user)
    _broadcast(task)
    return task


@transaction.atomic
def complete(task_id, user):
    task = _lock(task_id)
    _require_helper(task, user)
    _require_status(task, S.IN_PROGRESS)
    if task.require_photo_proof and not task.messages.filter(
        kind="photo", tag="end", sender=user, created_at__gte=task.started_at
    ).exists():
        raise ValidationError(
            {"detail": "An End photo is required: take a photo in the chat and tap End."}
        )
    now = timezone.now()
    task.status, task.completed_at = S.COMPLETED, now
    task.save(update_fields=["status", "completed_at"])
    _record(task, user, S.IN_PROGRESS, S.COMPLETED, now)
    post_system_message(task, f"{user.display_name} completed the task.")
    _notify_owners(task, N.Type.COMPLETED, f"{user.display_name} completed: {task.title}", user)
    _broadcast(task)
    return task


@transaction.atomic
def reassign(task_id, user, helper):
    task = _lock(task_id)
    allowed = user.role in (User.Role.PLACE_ADMIN, User.Role.MANAGER) and (
        task.manager_id == user.id or (task.manager_id and is_above(user, task.manager))
    )
    if not allowed:
        raise PermissionDenied("Only the manager of this task, or their place admin, can reassign it.")
    _require_status(task, S.REJECTED)
    _check_helper(user, helper)
    now = timezone.now()
    task.assigned_to, task.manager_id, task.status, task.accepted_at = helper, helper.parent_id, S.ASSIGNED, None
    task.save(update_fields=["assigned_to", "manager", "status", "accepted_at"])
    TaskAssignment.objects.create(task=task, helper=helper, assigned_at=now)
    _record(task, user, S.REJECTED, S.ASSIGNED, now)
    post_system_message(task, f"{user.display_name} reassigned this task to {helper.display_name}.")
    notify(helper, N.Type.ASSIGNED, task, f"New task: {task.title}")
    _broadcast(task)
    return task
