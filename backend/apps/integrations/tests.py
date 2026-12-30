import io
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import ADIdentity, Role, RoleAssignment, User
from apps.entitlements.models import Entitlement
from apps.integrations.models import ImportJob, SyncHistory
from apps.organization.models import OrganizationalUnit
from apps.systems.models import SystemCatalog, SystemRole


@override_settings(
    DEMO_MODE=True,
    ENVIRONMENT="development",
    AD_ENABLED=False,
    SMTP_ENABLED=False,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class IntegrationsStage2Tests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.r_super = Role.objects.create(code=Role.CODE_SUPERADMIN, name="Superadmin")
        self.r_user = Role.objects.create(code=Role.CODE_USER, name="Użytkownik")

        self.ou_jrg = OrganizationalUnit.objects.create(
            name="JRG Oświęcim",
            short_name="JRG-OSW",
            ad_ou_dn="OU=JRG,OU=KP-Oswiecim,DC=demo,DC=local",
        )
        self.superadmin = User.objects.create_superuser(
            username="super_test", password="TestPassword!2026", email="super@test.local"
        )
        RoleAssignment.objects.create(user=self.superadmin, role=self.r_super)

        self.regular = User.objects.create_user(
            username="jan.test", password="TestPassword!2026", email="jan@test.local", org_unit=self.ou_jrg
        )
        RoleAssignment.objects.create(user=self.regular, role=self.r_user)

        self.disabled_existing = User.objects.create_user(
            username="piotr.kaminski",
            password="TestPassword!2026",
            email="piotr@test.local",
            org_unit=self.ou_jrg,
            is_active=True,
        )
        self.sys_ezd = SystemCatalog.objects.create(code="EZD", name="EZD")
        self.role_ezd = SystemRole.objects.create(system=self.sys_ezd, code="EMP", name="Pracownik")
        self.ent_existing = Entitlement.objects.create(
            user=self.disabled_existing,
            system=self.sys_ezd,
            system_role=self.role_ezd,
            status=Entitlement.STATUS_ACTIVE,
            granted_at="2026-01-01",
            grant_basis="Wniosek testowy",
        )

    def test_regular_user_cannot_access_integrations(self):
        self.client.force_authenticate(user=self.regular)
        self.assertEqual(self.client.get("/api/v1/integrations/ad/status/").status_code, 403)
        self.assertEqual(self.client.post("/api/v1/integrations/ad/sync/", {}, format="json").status_code, 403)
        self.assertEqual(self.client.get("/api/v1/integrations/smtp/status/").status_code, 403)

    def test_ad_demo_test_and_sync_preserves_history_for_disabled_account(self):
        self.client.force_authenticate(user=self.superadmin)
        resp_test = self.client.post("/api/v1/integrations/ad/test/", {}, format="json")
        self.assertEqual(resp_test.status_code, 200)
        self.assertTrue(resp_test.data["ok"])
        self.assertEqual(resp_test.data["mode"], "AD_DEMO_SIM")

        resp_sync = self.client.post("/api/v1/integrations/ad/sync/", {"mode": "FULL"}, format="json")
        self.assertEqual(resp_sync.status_code, 200)
        self.assertEqual(resp_sync.data["status"], "SUCCESS")
        self.assertTrue(SyncHistory.objects.exists())

        # Nowy użytkownik został utworzony z ADIdentity (bez hasła domenowego)
        new_user = User.objects.get(username="tomasz.nowicki.ad")
        self.assertTrue(new_user.is_ad_user)
        self.assertFalse(new_user.has_usable_password())
        self.assertTrue(ADIdentity.objects.filter(user=new_user).exists())

        # Wyłączone konto zachowało uprawnienie i historię, ale zostało oznaczone TO_VERIFY
        self.ent_existing.refresh_from_db()
        self.assertEqual(self.ent_existing.status, Entitlement.STATUS_TO_VERIFY)
        self.assertTrue(self.ent_existing.needs_verification)

    def test_smtp_status_and_test_email(self):
        from django.core import mail

        mail.outbox.clear()
        self.client.force_authenticate(user=self.superadmin)
        resp_st = self.client.get("/api/v1/integrations/smtp/status/")
        self.assertEqual(resp_st.status_code, 200)

        resp_send = self.client.post(
            "/api/v1/integrations/smtp/test/",
            {"recipient": "odbiorca@test.local"},
            format="json",
        )
        self.assertEqual(resp_send.status_code, 200)
        self.assertTrue(resp_send.data["ok"])
        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertTrue(len(sent.alternatives) >= 1)
        html_body, mime_type = sent.alternatives[0]
        self.assertEqual(mime_type, "text/html")
        self.assertIn("eUprawnienia", html_body)
        self.assertIn("KP PSP", html_body)

    def test_deadline_reminders_digest_and_dry_run(self):
        from datetime import timedelta
        from django.core import mail
        from django.utils import timezone
        from apps.lifecycle.models import AccessReview

        today = timezone.localdate()
        self.disabled_existing.is_active = False
        self.disabled_existing.save(update_fields=["is_active"])
        Entitlement.objects.create(
            user=self.regular,
            system=self.sys_ezd,
            system_role=self.role_ezd,
            status=Entitlement.STATUS_EXPIRING,
            granted_at=today - timedelta(days=30),
            valid_until=today + timedelta(days=5),
            grant_basis="Dostęp czasowy test",
        )
        AccessReview.objects.create(
            system=self.sys_ezd,
            owner=self.superadmin,
            title="Przegląd EZD Q1",
            due_date=today + timedelta(days=3),
            status="OPEN",
        )

        mail.outbox.clear()
        self.client.force_authenticate(user=self.superadmin)
        resp_dry = self.client.post("/api/v1/integrations/smtp/send-reminders/", {"dry_run": True}, format="json")
        self.assertEqual(resp_dry.status_code, 200)
        self.assertTrue(resp_dry.data["dry_run"])
        self.assertEqual(len(mail.outbox), 0)
        self.assertGreaterEqual(resp_dry.data["recipients_count"], 1)

        resp_send = self.client.post("/api/v1/integrations/smtp/send-reminders/", {"dry_run": False}, format="json")
        self.assertEqual(resp_send.status_code, 200)
        self.assertGreaterEqual(resp_send.data["sent_count"], 1)
        self.assertGreaterEqual(len(mail.outbox), 1)
        super_msgs = [m for m in mail.outbox if "super@test.local" in m.to]
        self.assertEqual(len(super_msgs), 1)
        html_body, _ = super_msgs[0].alternatives[0]
        self.assertIn("Przegląd EZD Q1", html_body)
        self.assertIn("Dostępy osób nieaktywnych", html_body)

    def test_csv_importer_dry_run_and_commit_missing_basis(self):
        self.client.force_authenticate(user=self.superadmin)
        csv_content = (
            "login;system;rola;konto;podstawa nadania\n"
            "jan.test;EZD;EMP;jan.ezd;\n"
            "nieistniejacy;EZD;EMP;x;Wniosek 1\n"
        ).encode("utf-8")

        # 1. Dry-run – walidacja bez zapisu
        f1 = SimpleUploadedFile("Ewidencja_uprawnien_KP_PSP.csv", csv_content, content_type="text/csv")
        resp_dry = self.client.post(
            "/api/v1/integrations/import/",
            {"file": f1, "import_type": "entitlements", "dry_run": "true"},
            format="multipart",
        )
        self.assertEqual(resp_dry.status_code, 200)
        self.assertTrue(resp_dry.data["dry_run"])
        self.assertEqual(resp_dry.data["total_rows"], 2)
        self.assertEqual(resp_dry.data["valid_rows"], 1)
        self.assertEqual(resp_dry.data["error_count"], 1)
        self.assertEqual(Entitlement.objects.filter(user=self.regular).count(), 0)

        # 2. Commit – zapisuje uprawnienie bez podstawy jako TO_VERIFY (bez fikcyjnego zatwierdzenia)
        f2 = SimpleUploadedFile("Ewidencja_uprawnien_KP_PSP.csv", csv_content, content_type="text/csv")
        resp_commit = self.client.post(
            "/api/v1/integrations/import/",
            {"file": f2, "import_type": "entitlements", "dry_run": "false"},
            format="multipart",
        )
        self.assertEqual(resp_commit.status_code, 200)
        self.assertEqual(resp_commit.data["created_count"], 1)

        ent = Entitlement.objects.get(user=self.regular, system=self.sys_ezd)
        self.assertEqual(ent.status, Entitlement.STATUS_TO_VERIFY)
        self.assertTrue(ent.needs_verification)
        self.assertIsNone(ent.approved_by)
        self.assertEqual(ImportJob.objects.count(), 2)
