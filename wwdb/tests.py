"""Tests for the WireLog web app.

Run them in the web container:

    docker compose exec web python manage.py test

They use a throwaway SQLite database, never persistent/winchdb.db, and do
not touch the MySQL telemetry database.
"""
import re

from django.apps import apps
from django.contrib.auth.models import User
from django.db import transaction
from django.test import TestCase
from django.urls import URLPattern, URLResolver, get_resolver, reverse

from .forms import StartCastForm
from .models import (
    Breaktest, Cast, DeploymentType, Location, Lubrication, Winch, Wire,
    WireRopeData,
)


def named_patterns(resolver=None):
    """Yield every named URL pattern outside the Django admin, once each."""
    resolver = resolver or get_resolver()
    for pattern in resolver.url_patterns:
        if isinstance(pattern, URLResolver):
            if pattern.namespace != 'admin':
                yield from named_patterns(pattern)
        elif isinstance(pattern, URLPattern) and pattern.name:
            yield pattern


def url_with_ids(pattern, pk):
    """Reverse a pattern, giving every URL argument the same record id."""
    names = re.findall(r'<(?:\w+:)?(\w+)>', str(pattern.pattern))
    return reverse(pattern.name, kwargs={name: pk for name in names})


# Pages that are expected to refuse a plain GET with no query string.
NOT_PAGES = {
    'logout',           # Logs the test client out.
    'chart_data_zoom',  # JSON endpoint: 400 without start/end/winch.
}


class EveryPageLoadsTests(TestCase):
    """Open every page with one bare record of each model in the database.

    Catches views that crash (500) because a template is missing, a view's
    arguments do not match its URL, or a form names a field that no longer
    exists.
    """

    @classmethod
    def setUpTestData(cls):
        cls.winch = Winch.objects.create(name='Winch 1')
        for model in apps.get_app_config('wwdb').get_models():
            if model is Winch:
                continue
            extra = {'winch': cls.winch, 'port': 5000} if model.__name__ == 'UDPStream' else {}
            with transaction.atomic():
                model.objects.create(**extra)

    def assert_no_page_crashes(self, user):
        self.client.force_login(user)
        crashes = []
        for pattern in named_patterns():
            if pattern.name in NOT_PAGES:
                continue
            url = url_with_ids(pattern, 1)
            try:
                response = self.client.get(url)
            except Exception as error:  # The test client re-raises view errors.
                crashes.append(f'{pattern.name} {url}: {type(error).__name__}: {error}')
                continue
            if response.status_code >= 500:
                crashes.append(f'{pattern.name} {url}: HTTP {response.status_code}')
        self.assertEqual(crashes, [], 'Pages crashed:\n' + '\n'.join(crashes))

    def test_every_page_loads_for_an_admin(self):
        self.assert_no_page_crashes(User.objects.create_superuser('admin', password='x'))

    def test_every_page_loads_for_a_user(self):
        self.assert_no_page_crashes(User.objects.create_user('user', password='x'))


class LoginRequiredTests(TestCase):

    def test_home_page_is_public(self):
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)

    def test_site_root_redirects_to_home(self):
        self.assertRedirects(self.client.get('/'), reverse('home'))

    def test_other_pages_redirect_to_login(self):
        for name in ('wirelist', 'castreport', 'breaktestlist', 'charts'):
            with self.subTest(page=name):
                url = reverse(name)
                response = self.client.get(url)
                self.assertRedirects(
                    response, f"{reverse('login')}?next={url}",
                    fetch_redirect_response=False,
                )

    def test_there_is_no_signup_page(self):
        self.assertEqual(self.client.get('/accounts/signup/').status_code, 404)


class AdminOnlyTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_superuser('admin', password='x')
        self.user = User.objects.create_user('user', password='x')

    def test_status_pages_are_admin_only(self):
        for name in ('servicestatus', 'logging_status'):
            with self.subTest(page=name):
                self.client.force_login(self.user)
                self.assertNotEqual(self.client.get(reverse(name)).status_code, 200)
                self.client.force_login(self.admin)
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_cast_editing_is_admin_only(self):
        cast = Cast.objects.create()
        for name in ('castedit', 'castmanualedit'):
            with self.subTest(page=name):
                self.client.force_login(self.user)
                self.assertEqual(self.client.get(reverse(name, args=[cast.pk])).status_code, 403)
                self.client.force_login(self.admin)
                self.assertEqual(self.client.get(reverse(name, args=[cast.pk])).status_code, 200)


class DeleteTests(TestCase):
    """Deletes must be POST requests from an administrator."""

    # (URL name, model) for the function-view deletes that take an id.
    DELETES = [
        ('wiredelete', Wire),
        ('wireropedatadelete', WireRopeData),
        ('locationdelete', Location),
    ]
    # (URL name, model) for the class-based DeleteViews.
    CLASS_DELETES = [
        ('castdelete', Cast),
        ('breaktestdelete', Breaktest),
        ('lubricationdelete', Lubrication),
    ]

    def setUp(self):
        self.admin = User.objects.create_superuser('admin', password='x')
        self.user = User.objects.create_user('user', password='x')

    def test_deletes_refuse_get(self):
        self.client.force_login(self.admin)
        for name, model in self.DELETES:
            with self.subTest(url=name):
                record = model.objects.create()
                self.assertEqual(self.client.get(reverse(name, args=[record.pk])).status_code, 405)
                self.assertTrue(model.objects.filter(pk=record.pk).exists())

    def test_users_cannot_delete(self):
        self.client.force_login(self.user)
        for name, model in self.DELETES + self.CLASS_DELETES:
            with self.subTest(url=name):
                record = model.objects.create()
                response = self.client.post(reverse(name, args=[record.pk]))
                self.assertEqual(response.status_code, 403)
                self.assertTrue(model.objects.filter(pk=record.pk).exists())

    def test_admins_can_delete(self):
        self.client.force_login(self.admin)
        for name, model in self.DELETES + self.CLASS_DELETES:
            with self.subTest(url=name):
                record = model.objects.create()
                response = self.client.post(reverse(name, args=[record.pk]))
                self.assertLess(response.status_code, 400)
                self.assertFalse(model.objects.filter(pk=record.pk).exists())


class DetailPageTests(TestCase):

    def setUp(self):
        self.client.force_login(User.objects.create_user('user', password='x'))

    def test_detail_pages_show_the_record(self):
        for name, model in (('breaktestdetail', Breaktest), ('lubricationdetail', Lubrication)):
            with self.subTest(page=name):
                record = model.objects.create()
                self.assertEqual(self.client.get(reverse(name, args=[record.pk])).status_code, 200)

    def test_detail_pages_404_for_missing_records(self):
        for name in ('breaktestdetail', 'lubricationdetail'):
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name, args=[999])).status_code, 404)


class WireListTests(TestCase):

    def test_wire_without_breaking_load_does_not_break_the_list(self):
        self.client.force_login(User.objects.create_user('user', password='x'))
        Wire.objects.create(status=True, wirerope=WireRopeData.objects.create(name='No load'))
        Wire.objects.create(status=True)  # No wire rope data at all.
        self.assertEqual(self.client.get(reverse('wirelist')).status_code, 200)


class ActiveStatusTests(TestCase):
    """Only active deployment types and winches are offered for new casts."""

    def setUp(self):
        self.client.force_login(User.objects.create_user('user', password='x'))

    def test_new_records_are_active_by_default(self):
        self.assertTrue(DeploymentType.objects.create(name='CTD').status)
        self.assertTrue(Winch.objects.create(name='Winch 1').status)

    def test_add_dialogs_start_ticked_and_say_what_active_means(self):
        for name, hint in (
            ('deploymenttableadd', 'Only active deployment types can be chosen for new casts.'),
            ('winchtableadd', 'Only active winches can be chosen for new casts'),
        ):
            with self.subTest(dialog=name):
                html = self.client.get(reverse(name)).content.decode()
                self.assertRegex(html, r'<input[^>]*name="status"[^>]*checked')
                self.assertIn('Active', html)
                self.assertIn(hint, html)

    def test_cast_start_offers_only_active_records(self):
        active = DeploymentType.objects.create(name='CTD')
        inactive = DeploymentType.objects.create(name='Coring', status=False)
        winch = Winch.objects.create(name='Winch 1')
        idle_winch = Winch.objects.create(name='Winch 2', status=False)
        form = StartCastForm()
        self.assertQuerySetEqual(form.fields['deploymenttype'].queryset, [active])
        self.assertQuerySetEqual(form.fields['winch'].queryset, [winch])
        self.assertNotIn(inactive, form.fields['deploymenttype'].queryset)
        self.assertNotIn(idle_winch, form.fields['winch'].queryset)

    def test_lists_show_active_or_inactive(self):
        DeploymentType.objects.create(name='Coring', status=False)
        Winch.objects.create(name='Winch 1')
        self.assertContains(self.client.get(reverse('deploymentlist')), 'Inactive')
        self.assertContains(self.client.get(reverse('winchlist')), '<td>Active</td>', html=False)

    def test_migration_activates_blank_statuses(self):
        from importlib import import_module
        migration = import_module('wwdb.migrations.0013_active_deployments_and_winches')
        deployment = DeploymentType.objects.create(name='Old', status=None)
        winch = Winch.objects.create(name='Old', status=None)
        retired = DeploymentType.objects.create(name='Retired', status=False)

        from django.db import connection
        migration.activate_blank_statuses(apps, connection.schema_editor())

        deployment.refresh_from_db(); winch.refresh_from_db(); retired.refresh_from_db()
        self.assertTrue(deployment.status)
        self.assertTrue(winch.status)
        self.assertFalse(retired.status)
