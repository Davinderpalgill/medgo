import pytest
from rest_framework.test import APIClient

from accounts.models import StaffRole, User
from tasks.models import Location

R = User.Role


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def world(db):
    """Admin; two places each with one place admin; Pharmacy has two managers (ic, m2), each with staff.

        admin
        +-- pa (place admin, Pharmacy)       +-- pa_lab (place admin, Laboratory)
        |   +-- ic (manager)  -> h1, h2      |   +-- ic_lab (manager) -> h_lab
        |   +-- m2 (manager)  -> h3
    """
    pharm = Location.objects.create(name="Pharmacy")
    lab = Location.objects.create(name="Laboratory")
    helper = StaffRole.objects.get_or_create(name="Helper")[0]

    def make(username, role, parent=None, **extra):
        return User.objects.create_user(username=username, password="pw-12345-x", role=role, parent=parent, **extra)

    pa = make("pa", R.PLACE_ADMIN)
    pa_lab = make("pa_lab", R.PLACE_ADMIN)
    pharm.admin, lab.admin = pa, pa_lab
    pharm.save()
    lab.save()
    ic = make("ic", R.MANAGER, pa)
    m2 = make("m2", R.MANAGER, pa)
    ic_lab = make("ic_lab", R.MANAGER, pa_lab)
    return {
        "pharm": pharm, "lab": lab,
        "admin": make("admin", R.ADMIN),
        "pa": pa, "pa_lab": pa_lab, "ic": ic, "m2": m2, "ic_lab": ic_lab,
        "h1": make("h1", R.HELPER, ic, staff_role=helper),
        "h2": make("h2", R.HELPER, ic, staff_role=helper),
        "h3": make("h3", R.HELPER, m2, staff_role=helper),
        "h_lab": make("h_lab", R.HELPER, ic_lab, staff_role=helper),
    }


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def api():
    return client_for


@pytest.fixture
def task(world, api):
    res = api(world["ic"]).post(
        "/api/tasks/", {"title": "Deliver insulin", "assigned_to": world["h1"].id}, format="json"
    )
    assert res.status_code == 201, res.data
    return res.data
