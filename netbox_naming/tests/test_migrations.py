from io import StringIO
from unittest import skipUnless

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase


class MigrationStateTest(TestCase):
    @skipUnless(settings.DEVELOPER, "NetBox's makemigrations requires DEVELOPER=True")
    def test_no_missing_migrations(self):
        out = StringIO()
        try:
            call_command("makemigrations", "netbox_naming", "--check", "--dry-run", stdout=out)
        except SystemExit:
            self.fail(f"Models differ from migrations on this NetBox version:\n{out.getvalue()}")
