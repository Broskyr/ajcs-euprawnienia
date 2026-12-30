from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleAssignment, User
from apps.audit.models import AuditEvent
from apps.audit.services import verify_audit_chain
from apps.documents.models import Document
from apps.entitlements.models import Entitlement
from apps.entitlements.services import refresh_entitlement_expiry_statuses
from apps.organization.models import OrganizationalUnit
from apps.requests_workflow.models import AccessRequest, RequestItem
from apps.requests_workflow.state_machine import (
    STATUS_FULFILLED,
    STATUS_PENDING_APPROVAL,
    STATUS_PENDING_FULFILLMENT,
    STATUS_REJECTED,
    STATUS_RETURNED,
)
from apps.systems.models import SystemCatalog, SystemRole


class EUprawnieniaMVPTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Role
        self.r_super = Role.objects.create(code=Role.CODE_SUPERADMIN, name="Superadmin")
        self.r_mgr = Role.objects.create(code=Role.CODE_ORG_MANAGER, name="Kierownik")
        self.r_owner = Role.objects.create(code=Role.CODE_SYSTEM_OWNER, name="Właściciel")
        self.r_admin = Role.objects.create(code=Role.CODE_SYSTEM_ADMIN, name="Admin")
        self.r_auditor = Role.objects.create(code=Role.CODE_AUDITOR, name="Audytor")
        self.r_user = Role.objects.create(code=Role.CODE_USER, name="Użytkownik")

        # Komórki
        self.ou_jrg = OrganizationalUnit.objects.create(name="JRG Oświęcim", short_name="JRG")
        self.ou_op = OrganizationalUnit.objects.create(name="Wydział Operacyjny", short_name="OP")

        # Użytkownicy
        def mkuser(username, org):
            u = User.objects.create_user(
                username=username,
                password="TestPassword!2026",
                first_name=username.title(),
                last_name="Testowy",
                org_unit=org,
                position="Funkcjonariusz",
            )
            return u

        self.mgr_jrg = mkuser("mgr_jrg", self.ou_jrg)
        self.ou_jrg.manager = self.mgr_jrg
        self.ou_jrg.save()
        RoleAssignment.objects.create(user=self.mgr_jrg, role=self.r_mgr, org_unit=self.ou_jrg)

        self.jan = mkuser("jan", self.ou_jrg)
        RoleAssignment.objects.create(user=self.jan, role=self.r_user)

        self.anna = mkuser("anna", self.ou_op)
        RoleAssignment.objects.create(user=self.anna, role=self.r_user)

        self.owner = mkuser("owner", self.ou_op)
        self.admin = mkuser("admin", self.ou_op)
        self.auditor = mkuser("auditor", self.ou_op)
        RoleAssignment.objects.create(user=self.auditor, role=self.r_auditor)

        self.owner_and_admin = mkuser("dual", self.ou_op)

        # Systemy
        self.sys_vpn = SystemCatalog.objects.create(
            code="VPN", name="VPN", owner=self.owner, review_frequency_days=90
        )
        self.sys_vpn.administrators.add(self.admin, self.owner_and_admin)
        self.role_vpn = SystemRole.objects.create(
            system=self.sys_vpn, code="USER", name="Użytkownik VPN"
        )

        self.sys_ezd = SystemCatalog.objects.create(
            code="EZD", name="EZD", owner=self.owner, review_frequency_days=180
        )
        self.sys_ezd.administrators.add(self.admin)
        self.role_ezd = SystemRole.objects.create(
            system=self.sys_ezd, code="EMP", name="Pracownik EZD"
        )

        RoleAssignment.objects.create(user=self.owner, role=self.r_owner, system=self.sys_vpn)
        RoleAssignment.objects.create(user=self.owner, role=self.r_owner, system=self.sys_ezd)
        RoleAssignment.objects.create(user=self.admin, role=self.r_admin, system=self.sys_vpn)
        RoleAssignment.objects.create(user=self.admin, role=self.r_admin, system=self.sys_ezd)
        RoleAssignment.objects.create(user=self.owner_and_admin, role=self.r_owner, system=self.sys_vpn)
        RoleAssignment.objects.create(user=self.owner_and_admin, role=self.r_admin, system=self.sys_vpn)

    def _login(self, user):
        self.client.force_authenticate(user=user)

    def test_manager_cannot_create_request_for_other_org_unit(self):
        self._login(self.mgr_jrg)
        resp = self.client.post(
            "/api/v1/requests/",
            {
                "subject_user": str(self.anna.id),
                "request_type": "GRANT",
                "justification": "Próba spoza komórki",
                "items": [{"system": str(self.sys_vpn.id), "system_role": str(self.role_vpn.id)}],
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(AuditEvent.objects.filter(action="REQUEST_CREATE_DENIED").exists())

    def test_full_multi_item_workflow_pdf_and_audit(self):
        # 1. Kierownik składa wniosek wielopozycyjny dla podległej osoby
        self._login(self.mgr_jrg)
        resp = self.client.post(
            "/api/v1/requests/",
            {
                "subject_user": str(self.jan.id),
                "request_type": "GRANT",
                "justification": "Potrzeby służbowe JRG Oświęcim",
                "items": [
                    {"system": str(self.sys_vpn.id), "system_role": str(self.role_vpn.id)},
                    {"system": str(self.sys_ezd.id), "system_role": str(self.role_ezd.id)},
                ],
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        req_id = resp.data["id"]
        self.assertTrue(resp.data["request_number"].startswith(f"WN/{timezone.localdate().year}/"))
        items = resp.data["items"]
        self.assertEqual(len(items), 2)
        vpn_item_id = items[0]["id"]
        ezd_item_id = items[1]["id"]

        # 2. Próba pominięcia etapu akceptacji (admin próbuje zrealizować PENDING_APPROVAL)
        self._login(self.admin)
        resp_skip = self.client.post(f"/api/v1/request-items/{vpn_item_id}/complete/", {}, format="json")
        self.assertEqual(resp_skip.status_code, 400)

        # 3. Właściciel zatwierdza pierwszą pozycję, odrzuca drugą (bez uzasadnienia -> 400)
        self._login(self.owner)
        resp_bad_rej = self.client.post(f"/api/v1/request-items/{ezd_item_id}/reject/", {}, format="json")
        self.assertEqual(resp_bad_rej.status_code, 400)

        resp_app = self.client.post(
            f"/api/v1/request-items/{vpn_item_id}/approve/",
            {"justification": "Zatwierdzono"},
            format="json",
        )
        self.assertEqual(resp_app.status_code, 200)
        self.assertEqual(resp_app.data["status"], STATUS_PENDING_FULFILLMENT)

        # Kluczowy warunek: akceptacja NIE tworzy jeszcze wpisu w ewidencji!
        self.assertEqual(Entitlement.objects.filter(user=self.jan).count(), 0)

        resp_rej = self.client.post(
            f"/api/v1/request-items/{ezd_item_id}/reject/",
            {"justification": "Brak uzasadnienia dla EZD"},
            format="json",
        )
        self.assertEqual(resp_rej.status_code, 200)
        self.assertEqual(resp_rej.data["status"], STATUS_REJECTED)

        # 4. Administrator realizuje zatwierdzoną pozycję
        self._login(self.admin)
        resp_done = self.client.post(
            f"/api/v1/request-items/{vpn_item_id}/complete/",
            {"account_identifier": "jan.vpn", "technical_notes": "Utworzono konto VPN"},
            format="json",
        )
        self.assertEqual(resp_done.status_code, 200)
        self.assertEqual(resp_done.data["status"], STATUS_FULFILLED)

        # Ponowna realizacja musi się nie powieść
        resp_double = self.client.post(
            f"/api/v1/request-items/{vpn_item_id}/complete/", {}, format="json"
        )
        self.assertEqual(resp_double.status_code, 400)

        # Ewidencja została zaktualizowana dopiero po realizacji!
        ent = Entitlement.objects.get(user=self.jan, system=self.sys_vpn)
        self.assertEqual(ent.account_identifier, "jan.vpn")
        self.assertEqual(ent.status, Entitlement.STATUS_ACTIVE)

        # Status zbiorczy i automatyczne generowanie PDF (jeśli WeasyPrint zainstalowany)
        req_obj = AccessRequest.objects.get(pk=req_id)
        self.assertEqual(req_obj.aggregate_status, "PARTIALLY_COMPLETED")
        self.assertEqual(Document.objects.filter(request=req_obj).count(), 1)

        # Integralność dziennika audytowego
        integrity = verify_audit_chain()
        self.assertTrue(integrity["valid"], integrity)

    def test_return_for_revision_creates_new_version(self):
        self._login(self.mgr_jrg)
        resp = self.client.post(
            "/api/v1/requests/",
            {
                "subject_user": str(self.jan.id),
                "request_type": "GRANT",
                "justification": "Wstępny opis",
                "items": [{"system": str(self.sys_vpn.id), "system_role": str(self.role_vpn.id)}],
            },
            format="json",
        )
        req_id = resp.data["id"]
        item_id = resp.data["items"][0]["id"]

        self._login(self.owner)
        resp_ret = self.client.post(
            f"/api/v1/request-items/{item_id}/return-for-revision/",
            {"justification": "Proszę uzupełnić datę końcową"},
            format="json",
        )
        self.assertEqual(resp_ret.status_code, 200)
        self.assertEqual(resp_ret.data["status"], STATUS_RETURNED)

        self._login(self.mgr_jrg)
        resp_rev = self.client.post(
            f"/api/v1/requests/{req_id}/revise/",
            {
                "justification": "Uzupełniony opis",
                "change_reason": "Dodano termin ważności",
                "items": [
                    {
                        "system": str(self.sys_vpn.id),
                        "system_role": str(self.role_vpn.id),
                        "valid_until": str(timezone.localdate() + timedelta(days=60)),
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(resp_rev.status_code, 200)
        self.assertEqual(resp_rev.data["current_version"], 2)
        self.assertEqual(len(resp_rev.data["versions"]), 2)
        active_items = [i for i in resp_rev.data["items"] if i["status"] == STATUS_PENDING_APPROVAL]
        self.assertEqual(len(active_items), 1)
        self.assertEqual(active_items[0]["version_number"], 2)

    def test_sod_blocks_same_person_approving_and_fulfilling(self):
        self._login(self.mgr_jrg)
        resp = self.client.post(
            "/api/v1/requests/",
            {
                "subject_user": str(self.jan.id),
                "request_type": "GRANT",
                "justification": "Test SoD",
                "items": [{"system": str(self.sys_vpn.id), "system_role": str(self.role_vpn.id)}],
            },
            format="json",
        )
        item_id = resp.data["items"][0]["id"]

        self._login(self.owner_and_admin)
        resp_app = self.client.post(f"/api/v1/request-items/{item_id}/approve/", {}, format="json")
        self.assertEqual(resp_app.status_code, 200)

        resp_ful = self.client.post(f"/api/v1/request-items/{item_id}/complete/", {}, format="json")
        self.assertEqual(resp_ful.status_code, 403)

    def test_idor_protection_user_cannot_view_audit_or_others_entitlements(self):
        Entitlement.objects.create(
            user=self.anna,
            system=self.sys_ezd,
            system_role=self.role_ezd,
            status=Entitlement.STATUS_ACTIVE,
            granted_at=timezone.localdate(),
        )
        self._login(self.jan)
        resp_audit = self.client.get("/api/v1/audit-events/")
        self.assertEqual(resp_audit.status_code, 403)

        resp_ents = self.client.get("/api/v1/entitlements/")
        self.assertEqual(resp_ents.status_code, 200)
        self.assertEqual(resp_ents.data["count"], 0)

    def test_expiry_never_auto_revokes_entitlement(self):
        ent = Entitlement.objects.create(
            user=self.jan,
            system=self.sys_vpn,
            system_role=self.role_vpn,
            status=Entitlement.STATUS_ACTIVE,
            granted_at=timezone.localdate() - timedelta(days=60),
            valid_until=timezone.localdate() - timedelta(days=1),
        )
        refresh_entitlement_expiry_statuses()
        ent.refresh_from_db()
        self.assertEqual(ent.status, Entitlement.STATUS_EXPIRED_NOT_REVOKED)
        self.assertIsNone(ent.revoked_at)
