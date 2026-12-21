"""Aggregations behind the dashboards.

Definitions (also in the README):
- Scope: assignments whose `assigned_at` falls in the range, tasks whose `created_at` does, limited to
  what the viewer may see: a manager their own team, a place admin all their managers, the admin
  everything (optionally one place or one manager).
- assigned / accepted / rejected / pending: counts of TaskAssignment rows by response, so a task
  rejected and then reassigned counts as two assignments.
- completed: tasks in scope with status 'completed'.
- avg acceptance (response) time: responded_at - assigned_at over accepted assignments.
- avg completion time: completed_at - accepted_at over completed tasks.
- avg trip time: time of the helper's End photo - time of their Start photo, over tasks in scope
  that have both (photo times are server time, so they cannot be edited by the helper).
- staff role filter: limits everything to assignments given to people with that role.
"""
from datetime import datetime, time, timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.db.models.functions import ExtractHour, Lower, TruncDate
from django.utils import timezone
from django.utils.dateparse import parse_date

from accounts.models import User
from chat.models import Message
from tasks.models import Location, Task, TaskAssignment

DURATION = DurationField()
R = TaskAssignment.Response


def parse_range(params):
    """Return aware (start, end_exclusive) datetimes; defaults to the last 30 days."""
    today = timezone.localdate()
    end_date = parse_date(params.get("to") or "") or today
    start_date = parse_date(params.get("from") or "") or end_date - timedelta(days=29)
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(start_date, time.min), tz)
    end = timezone.make_aware(datetime.combine(end_date + timedelta(days=1), time.min), tz)
    return start, end


def _secs(value):
    return round(value.total_seconds()) if value is not None else None


def _response_time():
    return ExpressionWrapper(F("responded_at") - F("assigned_at"), output_field=DURATION)


def _work_time():
    return ExpressionWrapper(F("completed_at") - F("accepted_at"), output_field=DURATION)


def _trip_times(tasks):
    """Overall and per-helper average seconds between the Start and End photo of a task."""
    by_task = {}
    for m in (
        Message.objects.filter(task__in=tasks, kind=Message.Kind.PHOTO).exclude(tag="")
        .order_by("created_at").only("task_id", "tag", "sender_id", "created_at")
    ):
        by_task.setdefault(m.task_id, {})[m.tag] = m  # the latest photo of each tag wins
    overall, per_helper = [], {}
    for pair in by_task.values():
        if "start" in pair and "end" in pair:
            secs = (pair["end"].created_at - pair["start"].created_at).total_seconds()
            if secs >= 0:
                overall.append(secs)
                per_helper.setdefault(pair["end"].sender_id, []).append(secs)
    mean = lambda xs: round(sum(xs) / len(xs)) if xs else None  # noqa: E731
    return mean(overall), {h: mean(v) for h, v in per_helper.items()}


def _name_q(prefix, text):
    """Match every word of `text` against a person's first name, last name or username."""
    q = Q()
    for word in text.split():
        q &= (Q(**{f"{prefix}first_name__icontains": word}) | Q(**{f"{prefix}last_name__icontains": word})
              | Q(**{f"{prefix}username__icontains": word}))
    return q


def scope_for(user, params):
    """(task filter, helper filter, group kind) for this viewer, narrowed by ?place= (admin) and ?manager=."""
    R = User.Role
    task_f, helper_f, group = {}, {}, None
    if user.role == R.MANAGER:
        task_f, helper_f = {"manager": user}, {"parent": user}
    elif user.role == R.PLACE_ADMIN:
        task_f, helper_f, group = {"manager__parent": user}, {"parent__parent": user}, "manager"
    else:
        group = "place"
        if params.get("place"):
            task_f["manager__parent__place_administered"] = params["place"]
            helper_f["parent__parent__place_administered"] = params["place"]
    if user.role != R.MANAGER and params.get("manager"):
        task_f["manager_id"] = params["manager"]
        helper_f["parent_id"] = params["manager"]
        group = None
    return task_f, helper_f, group


def build_summary(start, end, task_filter=None, helper_filter=None, group=None, staff_role_id=None, search=""):
    assignments = TaskAssignment.objects.filter(assigned_at__gte=start, assigned_at__lt=end)
    tasks = Task.objects.filter(created_at__gte=start, created_at__lt=end)
    if task_filter:
        assignments = assignments.filter(**{f"task__{k}": v for k, v in task_filter.items()})
        tasks = tasks.filter(**task_filter)
    if staff_role_id:
        assignments = assignments.filter(helper__staff_role_id=staff_role_id)
        tasks = tasks.filter(assigned_to__staff_role_id=staff_role_id)

    search = (search or "").strip()
    if search:
        assignments = assignments.filter(_name_q("helper__", search))
        tasks = tasks.filter(_name_q("assigned_to__", search))

    accepted_a = assignments.filter(response=R.ACCEPTED)
    completed_t = tasks.filter(status=Task.Status.COMPLETED)

    avg_travel, travel_by_helper = _trip_times(tasks)

    totals = {
        "assigned": assignments.count(),
        "accepted": accepted_a.count(),
        "rejected": assignments.filter(response=R.REJECTED).count(),
        "pending": assignments.filter(response=R.PENDING).count(),
        "completed": completed_t.count(),
        "avg_acceptance_seconds": _secs(
            accepted_a.aggregate(v=Avg(_response_time()))["v"]
        ),
        "avg_completion_seconds": _secs(
            completed_t.filter(accepted_at__isnull=False).aggregate(v=Avg(_work_time()))["v"]
        ),
        "avg_travel_seconds": avg_travel,
    }

    reasons = (
        assignments.filter(response=R.REJECTED)
        .annotate(reason=Lower("rejection_reason"))
        .values("reason").annotate(count=Count("id")).order_by("-count")[:10]
    )

    hours = dict(
        assignments.annotate(h=ExtractHour("assigned_at")).values_list("h")
        .annotate(c=Count("id")).values_list("h", "c")
    )
    peak_hours = [{"hour": h, "count": hours.get(h, 0)} for h in range(24)]

    daily = {}

    def bump(day, key, count):
        daily.setdefault(day, {"date": day.isoformat(), "assigned": 0, "accepted": 0,
                               "rejected": 0, "completed": 0})[key] += count

    for row in (
        assignments.annotate(d=TruncDate("assigned_at")).values("d")
        .annotate(
            assigned=Count("id"),
            accepted=Count("id", filter=Q(response=R.ACCEPTED)),
            rejected=Count("id", filter=Q(response=R.REJECTED)),
        )
    ):
        for key in ("assigned", "accepted", "rejected"):
            bump(row["d"], key, row[key])
    for row in (
        completed_t.annotate(d=TruncDate("created_at")).values("d").annotate(c=Count("id"))
    ):
        bump(row["d"], "completed", row["c"])

    status_counts = dict(tasks.values_list("status").annotate(c=Count("id")))

    summary = {
        "range": {"from": start.date().isoformat(), "to": (end - timedelta(days=1)).date().isoformat()},
        "totals": totals,
        "rejection_reasons": [
            {"reason": r["reason"] or "(no reason)", "count": r["count"]} for r in reasons
        ],
        "peak_hours": peak_hours,
        "timeseries": [daily[d] for d in sorted(daily)],
        "status_distribution": [
            {"status": s.value, "label": s.label, "count": status_counts.get(s.value, 0)}
            for s in Task.Status
        ],
        "helpers": _helper_rows(assignments, completed_t, helper_filter, travel_by_helper, staff_role_id, search),
    }

    if group:
        rows = _group_rows(assignments, tasks, group)
        summary["groups"] = {"kind": group, "rows": rows}
        summary["busiest"] = sorted(rows, key=lambda r: r["assigned"], reverse=True)[:5]
    return summary


def _helper_rows(assignments, completed_t, helper_filter, travel_by_helper, staff_role_id=None, search=""):
    helpers = User.objects.filter(role=User.Role.HELPER, is_active=True)
    if helper_filter:
        helpers = helpers.filter(**helper_filter)
    if staff_role_id:
        helpers = helpers.filter(staff_role_id=staff_role_id)
    if search:
        helpers = helpers.filter(_name_q("", search))
    stats = {
        r["helper_id"]: r
        for r in assignments.values("helper_id").annotate(
            assigned=Count("id"),
            accepted=Count("id", filter=Q(response=R.ACCEPTED)),
            rejected=Count("id", filter=Q(response=R.REJECTED)),
            avg_response=Avg(_response_time(), filter=Q(responded_at__isnull=False)),
        )
    }
    done = {
        r["assigned_to_id"]: r
        for r in completed_t.values("assigned_to_id").annotate(
            completed=Count("id"),
            avg_completion=Avg(_work_time(), filter=Q(accepted_at__isnull=False)),
        )
    }
    rows = []
    for helper in helpers.select_related("parent", "staff_role").order_by("username"):
        s, d = stats.get(helper.id, {}), done.get(helper.id, {})
        rows.append({
            "id": helper.id,
            "name": helper.display_name,
            "staff_role": helper.staff_role.name if helper.staff_role else None,
            "manager": helper.parent.display_name if helper.parent else None,
            "assigned": s.get("assigned", 0),
            "accepted": s.get("accepted", 0),
            "rejected": s.get("rejected", 0),
            "completed": d.get("completed", 0),
            "avg_response_seconds": _secs(s.get("avg_response")),
            "avg_completion_seconds": _secs(d.get("avg_completion")),
            "avg_travel_seconds": travel_by_helper.get(helper.id),
        })
    return rows


def _place_names(ids):
    return dict(Location.objects.filter(pk__in=ids).values_list("id", "name"))


def _person_names(ids):
    return {u.id: u.display_name for u in User.objects.filter(pk__in=ids)}


# How rows are grouped: the id path on a task, and how to turn ids into names.
GROUPS = {
    "place": ("manager__parent__place_administered__id", _place_names),
    "manager": ("manager_id", _person_names),
}


def _group_rows(assignments, tasks, group):
    """One row per place (admin's view) or per manager (place admin's view)."""
    key, names_for = GROUPS[group]
    akey = f"task__{key}"
    rows = {}

    def blank(gid):
        return {"id": gid, "assigned": 0, "accepted": 0, "rejected": 0, "completed": 0,
                "avg_acceptance_seconds": None, "avg_completion_seconds": None}

    for r in assignments.values(akey).annotate(
        assigned=Count("id"),
        accepted=Count("id", filter=Q(response=R.ACCEPTED)),
        rejected=Count("id", filter=Q(response=R.REJECTED)),
        avg_acceptance=Avg(_response_time(), filter=Q(response=R.ACCEPTED)),
    ):
        row = rows.setdefault(r[akey], blank(r[akey]))
        row.update(assigned=r["assigned"], accepted=r["accepted"], rejected=r["rejected"],
                   avg_acceptance_seconds=_secs(r["avg_acceptance"]))
    for r in (
        tasks.filter(status=Task.Status.COMPLETED).values(key)
        .annotate(completed=Count("id"), avg_completion=Avg(_work_time(), filter=Q(accepted_at__isnull=False)))
    ):
        row = rows.setdefault(r[key], blank(r[key]))
        row.update(completed=r["completed"], avg_completion_seconds=_secs(r["avg_completion"]))
    names = names_for([gid for gid in rows if gid is not None])
    for gid, row in rows.items():
        row["name"] = names.get(gid, "Not assigned yet")
    return sorted(rows.values(), key=lambda r: r["name"])
