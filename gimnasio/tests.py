from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Membresia, Plan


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
