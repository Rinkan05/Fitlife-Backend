from datetime import timedelta
from django.contrib.auth.models import AnonymousUser, User
from django.core.management import call_command, CommandError
from django.test import RequestFactory, TestCase
from django.test.utils import override_settings
from rest_framework.test import APIClient
from unittest.mock import patch
import os

from .models import ClaseGrupal, Membresia, Pago, Plan, RegistroAcceso, Reserva
from .views import login_view


class LoginRedirectSecurityTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user = User.objects.create_user(username='login-member', password='safe-test-password')

    @override_settings(ALLOWED_HOSTS=['testserver'])
    @patch('gimnasio.views.messages.success')
    @patch('gimnasio.views.login')
    @patch('gimnasio.views.authenticate')
    def test_external_next_url_falls_back_to_api_root(self, authenticate, login, success_message):
        authenticate.return_value = self.user
        request = self.factory.post(
            '/login/?next=https://attacker.example',
            {'username': self.user.username, 'password': 'safe-test-password'},
        )
        request.user = AnonymousUser()

        response = login_view(request)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/')

    @override_settings(ALLOWED_HOSTS=['testserver'])
    @patch('gimnasio.views.messages.success')
    @patch('gimnasio.views.login')
    @patch('gimnasio.views.authenticate')
    def test_local_next_url_is_preserved(self, authenticate, login, success_message):
        authenticate.return_value = self.user
        request = self.factory.post(
            '/login/?next=/planes/',
            {'username': self.user.username, 'password': 'safe-test-password'},
        )
        request.user = AnonymousUser()

        response = login_view(request)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/planes/')


class PlanApiCrudTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(username='plan-admin', password='pass', is_staff=True)
        self.member = User.objects.create_user(username='plan-member', password='pass')
        self.plan = Plan.objects.create(nombre='Mensual', precio='10000.00', duracion_dias=30)
        self.url = '/api/planes/'

    def test_catalog_is_public_but_only_staff_can_write(self):
        self.assertEqual(self.client.get(self.url).status_code, 200)

        self.client.force_authenticate(user=self.member)
        response = self.client.post(self.url, {
            'nombre': 'Trimestral',
            'precio': '25000.00',
            'duracion_dias': 90,
        }, format='json')
        self.assertEqual(response.status_code, 403)

        self.client.force_authenticate(user=self.admin)
        response = self.client.post(self.url, {
            'nombre': 'Inválido',
            'precio': '0.00',
            'duracion_dias': 0,
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('precio', response.data)
        self.assertIn('duracion_dias', response.data)

        response = self.client.post(self.url, {
            'nombre': 'Trimestral',
            'precio': '25000.00',
            'duracion_dias': 90,
        }, format='json')
        self.assertEqual(response.status_code, 201)

    def test_staff_can_edit_and_delete_unreferenced_plans(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.patch(f'{self.url}{self.plan.id}/', {
            'nombre': 'Mensual Plus',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.nombre, 'Mensual Plus')

        response = self.client.delete(f'{self.url}{self.plan.id}/')
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Plan.objects.filter(id=self.plan.id).exists())

    def test_plan_cannot_be_deleted_when_a_membership_references_it(self):
        from django.utils import timezone

        self.client.force_authenticate(user=self.admin)
        Membresia.objects.create(
            usuario=self.member,
            plan=self.plan,
            fecha_inicio=timezone.localdate(),
            fecha_fin=timezone.localdate(),
        )

        response = self.client.delete(f'{self.url}{self.plan.id}/')
        self.assertEqual(response.status_code, 400)
        self.assertIn('membresías o pagos asociados', response.data['detail'])


class UsuarioApiCrudTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(username='account-admin', password='pass', is_staff=True)
        self.member = User.objects.create_user(username='account-member', password='pass')
        self.url = '/api/usuarios/'

    def test_only_staff_can_manage_users_and_passwords_are_never_returned(self):
        self.client.force_authenticate(user=self.member)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)
        response = self.client.post(self.url, {'username': 'new-member'}, format='json')
        self.assertEqual(response.status_code, 403)

        self.client.force_authenticate(user=self.admin)
        response = self.client.post(self.url, {
            'username': 'new-member',
            'email': 'new-member@example.com',
            'password': 'nZ8!qP5#tR2v',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertNotIn('password', response.data)

        created_user = User.objects.get(username='new-member')
        self.assertTrue(created_user.check_password('nZ8!qP5#tR2v'))
        self.assertFalse(created_user.is_staff)

        response = self.client.patch(f'{self.url}{created_user.id}/', {
            'first_name': 'Nuevo',
            'password': 'tR2v!nZ8#qP5',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('password', response.data)
        created_user.refresh_from_db()
        self.assertTrue(created_user.check_password('tR2v!nZ8#qP5'))
        self.assertEqual(created_user.first_name, 'Nuevo')

        response = self.client.delete(f'{self.url}{created_user.id}/')
        self.assertEqual(response.status_code, 204)
        self.assertFalse(User.objects.filter(pk=created_user.pk).exists())

    def test_cannot_delete_self_admin_or_user_with_membership_history(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.delete(f'{self.url}{self.admin.id}/')
        self.assertEqual(response.status_code, 400)

        response = self.client.delete(f'{self.url}{self.member.id}/')
        self.assertEqual(response.status_code, 204)

        member_with_history = User.objects.create_user(username='member-history', password='pass')
        plan = Plan.objects.create(nombre='Mensual', precio='10000.00', duracion_dias=30)
        from django.utils import timezone

        Membresia.objects.create(
            usuario=member_with_history,
            plan=plan,
            fecha_inicio=timezone.localdate(),
            fecha_fin=timezone.localdate(),
        )
        response = self.client.delete(f'{self.url}{member_with_history.id}/')
        self.assertEqual(response.status_code, 400)
        self.assertTrue(User.objects.filter(pk=member_with_history.pk).exists())

    def test_staff_can_assign_and_replace_a_plan_without_creating_a_payment(self):
        from django.utils import timezone

        first_plan = Plan.objects.create(nombre='Mensual', precio='10000.00', duracion_dias=30)
        next_plan = Plan.objects.create(nombre='Trimestral', precio='25000.00', duracion_dias=90)
        today = timezone.localdate()
        url = f'{self.url}{self.member.id}/asignar-plan/'
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(url, {'plan_id': first_plan.id}, format='json')
        self.assertEqual(response.status_code, 200)
        membership = Membresia.objects.get(usuario=self.member)
        qr_code = membership.codigo_qr
        self.assertEqual(membership.plan, first_plan)
        self.assertEqual(membership.fecha_inicio, today)
        self.assertEqual(membership.fecha_fin, today + timedelta(days=30))
        self.assertEqual(membership.estado, 'Activa')
        self.assertFalse(Pago.objects.filter(usuario=self.member).exists())

        response = self.client.post(url, {'plan_id': next_plan.id}, format='json')
        self.assertEqual(response.status_code, 200)
        membership.refresh_from_db()
        self.assertEqual(membership.plan, next_plan)
        self.assertEqual(membership.fecha_inicio, today)
        self.assertEqual(membership.fecha_fin, today + timedelta(days=90))
        self.assertEqual(membership.codigo_qr, qr_code)
        self.assertFalse(Pago.objects.filter(usuario=self.member).exists())
        users_response = self.client.get(self.url)
        assigned_user = next(user for user in users_response.data if user['id'] == self.member.id)
        self.assertEqual(assigned_user['plan_actual_id'], next_plan.id)
        self.assertEqual(assigned_user['plan_actual'], next_plan.nombre)

    def test_only_staff_can_assign_plans_to_users(self):
        plan = Plan.objects.create(nombre='Mensual', precio='10000.00', duracion_dias=30)
        self.client.force_authenticate(user=self.member)

        response = self.client.post(
            f'{self.url}{self.member.id}/asignar-plan/',
            {'plan_id': plan.id},
            format='json',
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Membresia.objects.filter(usuario=self.member).exists())


class PrivateApiDataTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.member = User.objects.create_user(username='private-member', password='pass')
        self.other_member = User.objects.create_user(username='other-member', password='pass')
        self.admin = User.objects.create_user(username='private-admin', password='pass', is_staff=True)
        self.plan = Plan.objects.create(nombre='Mensual', precio='10000.00', duracion_dias=30)
        from django.utils import timezone

        self.membership = Membresia.objects.create(
            usuario=self.member,
            plan=self.plan,
            fecha_inicio=timezone.localdate(),
            fecha_fin=timezone.localdate(),
        )
        self.other_membership = Membresia.objects.create(
            usuario=self.other_member,
            plan=self.plan,
            fecha_inicio=timezone.localdate(),
            fecha_fin=timezone.localdate(),
        )
        self.clase = ClaseGrupal.objects.create(
            nombre='Yoga',
            instructor='Instructor',
            fecha_hora=timezone.now(),
            cupo_maximo=10,
        )
        self.reserva = Reserva.objects.create(usuario=self.member, clase=self.clase)
        self.other_reserva = Reserva.objects.create(usuario=self.other_member, clase=self.clase)
        self.registro = RegistroAcceso.objects.create(membresia=self.membership, acceso_concedido=True)
        self.other_registro = RegistroAcceso.objects.create(
            membresia=self.other_membership,
            acceso_concedido=True,
        )

    def test_member_reads_only_their_own_memberships_reservations_and_access_logs(self):
        self.client.force_authenticate(user=self.member)

        membership_response = self.client.get('/api/membresias/')
        self.assertEqual(membership_response.status_code, 200)
        self.assertEqual([item['id'] for item in membership_response.data], [self.membership.id])

        reservation_response = self.client.get('/api/reservas/')
        self.assertEqual(reservation_response.status_code, 200)
        self.assertEqual([item['id'] for item in reservation_response.data], [self.reserva.id])

        access_response = self.client.get('/api/registros-acceso/')
        self.assertEqual(access_response.status_code, 200)
        self.assertEqual([item['id'] for item in access_response.data], [self.registro.id])

    def test_members_cannot_write_memberships_or_schedule_classes(self):
        self.client.force_authenticate(user=self.member)
        response = self.client.post('/api/membresias/', {}, format='json')
        self.assertEqual(response.status_code, 403)

        response = self.client.post('/api/clases/', {
            'nombre': 'Spinning',
            'instructor': 'Instructor',
            'fecha_hora': '2026-12-03T10:00:00Z',
            'cupo_maximo': 10,
        }, format='json')
        self.assertEqual(response.status_code, 403)

        response = self.client.get('/api/clases/')
        self.assertEqual(response.status_code, 200)

    def test_private_api_lists_require_authentication(self):
        response = APIClient().get('/api/membresias/')
        self.assertIn(response.status_code, (401, 403))

        response = APIClient().get('/api/reservas/')
        self.assertIn(response.status_code, (401, 403))


class SeedCommandSafetyTests(TestCase):
    @override_settings(DEBUG=False)
    def test_seed_command_is_disabled_outside_debug(self):
        with self.assertRaises(CommandError):
            call_command('poblar_datos')

    @override_settings(DEBUG=True)
    @patch.dict(os.environ, {'DEMO_ADMIN_PASSWORD': '', 'DEMO_USER_PASSWORD': ''})
    def test_seed_command_requires_demo_passwords(self):
        with self.assertRaises(CommandError):
            call_command('poblar_datos')
