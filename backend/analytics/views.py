from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import CanSeeDashboards

from .queries import build_summary, parse_range, scope_for


class SummaryView(APIView):
    """Dashboard numbers for whoever is asking: a manager sees their own team, a place admin all of their
    managers (narrow with ?manager=<id>), the admin everything (narrow with ?place=<id> or ?manager=<id>).
    Also ?staff_role=<id>, ?search=<name> and the date range ?from=&to= (YYYY-MM-DD)."""

    permission_classes = [CanSeeDashboards]

    def get(self, request):
        start, end = parse_range(request.query_params)
        task_filter, helper_filter, group = scope_for(request.user, request.query_params)
        data = build_summary(
            start, end, task_filter=task_filter, helper_filter=helper_filter, group=group,
            staff_role_id=request.query_params.get("staff_role") or None,
            search=request.query_params.get("search", ""),
        )
        place = request.user.place
        data["viewer"] = {"role": request.user.role, "place": {"id": place.id, "name": place.name} if place else None}
        return Response(data)
