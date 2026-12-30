from datetime import timedelta

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core import mail
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from rard.research.models import Antiquarian
from rard.research.views import HomeView
from rard.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


class TestHomeView(TestCase):
    def test_get_home_template_authenticated(self):
        view = HomeView()
        request = RequestFactory().get("/")
        request.user = UserFactory()

        view.request = request

        self.assertIn(
            "research/home.html",
            view.get_template_names(),
        )

    def test_get_home_template_not_authenticated(self):
        view = HomeView()
        request = RequestFactory().get("/")
        request.user = AnonymousUser()  # type: ignore

        view.request = request

        self.assertIn(
            "pages/front.html",
            view.get_template_names(),
        )

    def test_home_lists_only_current_users_active_locks(self):
        user = UserFactory()
        other_user = UserFactory()
        now = timezone.now()
        records = {}
        for label, owner, deadline in (
            ("Active timed record", user, now + timedelta(days=3, hours=1)),
            ("Active indefinite record", user, None),
            ("Expired record", user, now - timedelta(days=1)),
            ("Other users record", other_user, None),
        ):
            record = Antiquarian.objects.create(name=label, re_code=str(len(records)))
            record.lock(owner, lock_until=deadline)
            records[label] = record

        records["Expired record"].request_lock(other_user)
        self.assertEqual(len(mail.outbox), 1)

        self.client.force_login(user)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "You are currently editing 2 items")
        self.assertContains(response, "Active timed record")
        self.assertContains(response, "Active indefinite record")
        self.assertContains(response, "Lock expires in 3\xa0days")
        self.assertNotContains(response, "Expired record")
        self.assertNotContains(response, "Other users record")
        # Viewing the dashboard must not delete locks or send expiry notifications.
        self.assertTrue(records["Expired record"].object_locks.exists())
        self.assertEqual(len(mail.outbox), 1)

    def test_home_shows_zero_when_all_locks_are_expired(self):
        user = UserFactory()
        record = Antiquarian.objects.create(name="Expired only record")
        record.lock(user, lock_until=timezone.now() - timedelta(days=1))

        self.client.force_login(user)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "You are currently editing 0 items")
        self.assertNotContains(response, "Expired only record")

    def test_home_shows_singular_for_one_indefinite_lock(self):
        user = UserFactory()
        record = Antiquarian.objects.create(name="Indefinite record")
        record.lock(user)

        self.client.force_login(user)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "You are currently editing 1 item")
        self.assertNotContains(response, "You are currently editing 1 items")
        self.assertNotContains(response, "Lock expires in")
