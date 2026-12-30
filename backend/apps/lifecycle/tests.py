from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleAssignment, User
from apps.entitlements.models import Entitlement
from apps.lifecycle.models import AccessReview, JobProfile, JobProfileItem, Substitution
from apps.organization.models import OrganizationalUnit
from apps.requests_workflow.models import AccessRequest
from apps.systems.models import SystemCatalog, SystemRole


class LifecycleStage3Tests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.r_super = Role.objects.create(code=Role.CODE_SUPERADMIN, name="Superadmin")
        self.r_owner = Role.objects.create(code=Role.CODE_SYSTEM_OWNER, name="Właściciel")
        self.r_auditor = Role.objects.create(code=Role.CODE_AUDITOR, name="Audytor")
        self.r_user = Role.objects.create(code=Role.CODE_USER, name="Użytkownik")

        self.ou = OrganizationalUnit.objects.create(name="JRG Oświęcim", short_name="JRG")
        self.superadmin = User.objects.create_superuser(
            username="super", password="TestPassword!2026", org_unit=self.ou
        )
        RoleAssignment.objects.create(user=self.superadmin, role=self.r_super)

        self.owner = User.objects.create_user(
            username="owner", password="TestPassword!2026", org_unit=self.ou
        )
        self.user = User.objects.create_user(
            username="jan", password="TestPassword!2026", org_unit=self.ou
        )
        RoleAssignment.objects.create(user=self.user, role=self.r_user)

        self.inactive = User.objects.create_user(
            username="byly", password="TestPassword!2026", org_unit=self.ou, is_active=False
        )

        self.sys = SystemCatalog.objects.create(
            code="SWD", name="SWD PSP", owner=self.owner, review_frequency_days=90
        )
        self.role = SystemRole.objects.create(system=self.sys, code="DISP", name="Dyżurny")
        RoleAssignment.objects.create(user=self.owner, role=self.r_owner, system=self.sys)

        self.ent_jan = Entitlement.objects.create(
            user=self.user,
            system=self.sys,
            system_role=self.role,
            status=Entitlement.STATUS_ACTIVE,
            granted_at=timezone.localdate() - timedelta(days=100),
        )
        self.ent_inactive = Entitlement.objects.create(
            user=self.inactive,
            system=self.sys,
            system_role=self.role,
            status=Entitlement.STATUS_ACTIVE,
            granted_at=timezone.localdate() - timedelta(days=100),
        )

    def test_matrix_and_csv_export(self):
        self.client.force_authenticate(user=self.superadmin)
        resp = self.client.get("/api/v1/matrix/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data["systems"]), 1)
        self.assertGreaterEqual(len(resp.data["rows"]), 2)

        exp = self.client.get("/api/v1/matrix/export/?export_format=csv")
        self.assertEqual(exp.status_code, 200)
        self.assertIn("text/csv", exp["Content-Type"])

    def test_access_review_confirm_and_revoke(self):
        self.client.force_authenticate(user=self.owner)
        review = AccessReview.objects.create(
            system=self.sys,
            owner=self.owner,
            title="Przegląd kwartalny SWD",
            due_date=timezone.localdate() + timedelta(days=7),
        )
        # Confirm Jan
        r1 = self.client.post(
            f"/api/v1/reviews/{review.id}/decide/",
            {"entitlement": str(self.ent_jan.id), "decision": "CONFIRM", "comment": "OK"},
            format="json",
        )
        self.assertEqual(r1.status_code, 200)
        self.ent_jan.refresh_from_db()
        self.assertEqual(self.ent_jan.last_reviewed_at, timezone.localdate())

        # Revoke inactive user
        r2 = self.client.post(
            f"/api/v1/reviews/{review.id}/decide/",
            {"entitlement": str(self.ent_inactive.id), "decision": "REVOKE", "comment": "Konto nieaktywne"},
            format="json",
        )
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.data["linked_request_number"].startswith("WN/"))
        self.ent_inactive.refresh_from_db()
        self.assertEqual(self.ent_inactive.status, Entitlement.STATUS_PENDING_REVOCATION)

    def test_offboarding_initiates_bulk_revoke(self):
        self.client.force_authenticate(user=self.superadmin)
        cands = self.client.get("/api/v1/offboarding/candidates/")
        self.assertEqual(cands.status_code, 200)
        ids = [c["id"] for c in cands.data]
        self.assertIn(str(self.inactive.id), ids)

        resp = self.client.post(
            f"/api/v1/offboarding/{self.inactive.id}/initiate/",
            {"reason": "Zakończenie służby"},
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["items_created"], 1)
        self.assertTrue(AccessRequest.objects.filter(id=resp.data["request_id"], request_type="BULK_REVOKE").exists())

    def test_reports_rbac_and_export(self):
        self.client.force_authenticate(user=self.user)
        self.assertEqual(self.client.get("/api/v1/reports/inactive_with_access/").status_code, 403)

        self.client.force_authenticate(user=self.superadmin)
        r = self.client.get("/api/v1/reports/inactive_with_access/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["count"], 1)

        csv_r = self.client.get("/api/v1/reports/inactive_with_access/?export_format=csv")
        self.assertEqual(csv_r.status_code, 200)

    def test_job_profiles_and_substitutions(self):
        jp = JobProfile.objects.create(name="Dyżurny SKKP", description="Profil testowy")
        JobProfileItem.objects.create(profile=jp, system=self.sys, system_role=self.role)
        Substitution.objects.create(
            principal=self.owner,
            deputy=self.user,
            scope_type="SYSTEM_OWNER",
            system=self.sys,
            start_date=timezone.localdate(),
            end_date=timezone.localdate() + timedelta(days=14),
        )
        self.client.force_authenticate(user=self.superadmin)
        self.assertEqual(len(self.client.get("/api/v1/job-profiles/").data), 1)
        self.assertEqual(len(self.client.get("/api/v1/substitutions/").data), 1)
