"""
Pruebas Unitarias y de Integración para SCRUM-138:
Vinculación y visualización compartida de transacciones entre Usuario y Cliente.

Verifica:
1. Detección de relación en ``CustomerUserAssignment`` al consultar por RUC/CI en ``/kiosk/api/customer-lookup/``.
2. Población automática de ``Transaction.usuario`` al formalizar una operación en ``/kiosk/api/transact/``.
3. Prioridad de usuario autenticado con asignación activa vs representante principal en ``CustomerUserAssignment``.
4. Visualización compartida de la orden en ``transaction_list.html`` y ``TransactionDetailView`` tanto por el usuario
   vinculado como por operadores, manteniendo aislamiento IDOR frente a terceros.
"""

from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from customers.models import Cliente, CustomerUserAssignment
from rates.models import Currency, ExchangeRate, SegmentCommission
from transactions.models import FacturaSeguraConfig, Transaction

User = get_user_model()


class KioskUserCustomerLinkTests(TestCase):
    """Suite de pruebas para vinculación Usuario ↔ Cliente en Kiosco y visibilidad compartida (SCRUM-138)."""

    def setUp(self):
        cfg = FacturaSeguraConfig.get_config()
        cfg.total_quota = 500
        cfg.used_quota = 0
        cfg.test_quota_reserved = 10
        cfg.test_quota_used = 0
        cfg.save()

        self.group_user, _ = Group.objects.get_or_create(name='user')
        self.group_operator, _ = Group.objects.get_or_create(name='operator')

        self.pyg = Currency.objects.create(code='PYG', name='Guaraní Paraguayo', symbol='Gs', decimals=0, is_active=True)
        self.usd = Currency.objects.create(code='USD', name='Dólar Estadounidense', symbol='$', decimals=2, is_active=True)

        now = timezone.now()
        ExchangeRate.objects.create(
            base_currency=self.usd,
            target_currency=self.pyg,
            buy_rate=Decimal('7800.00'),
            sell_rate=Decimal('7900.00'),
            valid_from=now - timezone.timedelta(days=1),
            is_active=True,
        )

        SegmentCommission.objects.create(
            segment=Cliente.Segmentacion.MINORISTA,
            commission_percentage=Decimal('1.00'),
            fixed_fee=Decimal('0.00'),
            spread_discount_percentage=Decimal('0.00'),
            is_active=True,
        )

        self.user_primary = User.objects.create_user(
            username='cliente_titular',
            email='titular@test.com',
            password='pass1234',
        )
        self.user_primary.groups.add(self.group_user)

        self.user_secondary = User.objects.create_user(
            username='cliente_apoderado',
            email='apoderado@test.com',
            password='pass1234',
        )
        self.user_secondary.groups.add(self.group_user)

        self.user_other = User.objects.create_user(
            username='tercero_ajeno',
            email='ajeno@test.com',
            password='pass1234',
        )
        self.user_other.groups.add(self.group_user)

        self.operator_user = User.objects.create_user(
            username='operador_sucursal',
            email='operador@test.com',
            password='pass1234',
            is_staff=True,
        )
        self.operator_user.groups.add(self.group_operator)

        self.cliente_linked = Cliente.objects.create(
            nombre='Empresa Vinculada S.A.',
            documento_ruc='80011223-4',
            correo='empresa@test.com',
            segmentacion=Cliente.Segmentacion.MINORISTA,
            is_active=True,
        )
        CustomerUserAssignment.objects.create(
            customer=self.cliente_linked,
            user=self.user_primary,
            is_primary_representative=True,
            is_active=True,
        )
        CustomerUserAssignment.objects.create(
            customer=self.cliente_linked,
            user=self.user_secondary,
            is_primary_representative=False,
            is_active=True,
        )

        self.cliente_unlinked = Cliente.objects.create(
            nombre='Cliente Sin Usuario',
            documento_ruc='5544332-1',
            correo='sinusuario@test.com',
            segmentacion=Cliente.Segmentacion.MINORISTA,
            is_active=True,
        )
        self.cliente_other = Cliente.objects.create(
            nombre='Otro Cliente',
            documento_ruc='9911223-0',
            correo='otro@test.com',
            segmentacion=Cliente.Segmentacion.MINORISTA,
            is_active=True,
        )
        CustomerUserAssignment.objects.create(
            customer=self.cliente_other,
            user=self.user_other,
            is_primary_representative=True,
            is_active=True,
        )

    def test_kiosk_lookup_detects_customer_user_assignment(self):
        """Al buscar por RUC/CI, /kiosk/api/customer-lookup/ detecta la relación en CustomerUserAssignment."""
        client = Client()
        resp = client.get(reverse('kiosk:api_customer_lookup'), {'doc': '80011223-4'})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data['found'])
        self.assertTrue(data['has_linked_user'])
        self.assertEqual(data['linked_user_id'], self.user_primary.id)
        self.assertEqual(data['linked_username'], 'cliente_titular')

        resp_unlinked = client.get(reverse('kiosk:api_customer_lookup'), {'doc': '5544332-1'})
        self.assertEqual(resp_unlinked.status_code, 200)
        data_unlinked = resp_unlinked.json()
        self.assertTrue(data_unlinked['found'])
        self.assertFalse(data_unlinked['has_linked_user'])
        self.assertIsNone(data_unlinked['linked_user_id'])

    def test_kiosk_transact_populates_transaction_user_from_assignment_when_anonymous(self):
        """En terminal anónima, /kiosk/api/transact/ popula tx.usuario desde CustomerUserAssignment."""
        client = Client()
        resp = client.post(reverse('kiosk:api_transact'), {
            'source_currency': 'PYG',
            'target_currency': 'USD',
            'amount': '797900',
            'amount_mode': 'source',
            'customer_ruc': '80011223-4',
            'is_test': 'true',
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['usuario_id'], self.user_primary.id)
        self.assertEqual(data['usuario_username'], 'cliente_titular')

        tx = Transaction.objects.get(id=data['transaction_id'])
        self.assertEqual(tx.usuario, self.user_primary)

    def test_kiosk_transact_prefers_authenticated_assigned_user(self):
        """Si opera un usuario autenticado asignado como apoderado en CustomerUserAssignment, tx.usuario lo registra."""
        client = Client()
        client.force_login(self.user_secondary)
        resp = client.post(reverse('kiosk:api_transact'), {
            'source_currency': 'PYG',
            'target_currency': 'USD',
            'amount': '797900',
            'amount_mode': 'source',
            'customer_ruc': '80011223-4',
            'is_test': 'true',
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        tx = Transaction.objects.get(id=data['transaction_id'])
        self.assertEqual(tx.usuario, self.user_secondary)

    def test_shared_visibility_in_transaction_list_and_detail_for_user_and_operator(self):
        """
        La orden generada en Kiosco debe verse en transaction_list.html y detalle tanto por el usuario
        vinculado en CustomerUserAssignment/tx.usuario como por operadores, manteniendo aislamiento IDOR.
        """
        kiosk_client = Client()
        resp = kiosk_client.post(reverse('kiosk:api_transact'), {
            'source_currency': 'PYG',
            'target_currency': 'USD',
            'amount': '797900',
            'amount_mode': 'source',
            'customer_ruc': '80011223-4',
            'is_test': 'true',
        })
        self.assertEqual(resp.status_code, 200)
        tx = Transaction.objects.get(id=resp.json()['transaction_id'])

        # 1. Usuario titular vinculado ve la orden en transaction_list.html y su detalle
        user_client = Client()
        user_client.force_login(self.user_primary)
        list_resp = user_client.get(reverse('transactions:list'))
        self.assertEqual(list_resp.status_code, 200)
        self.assertTemplateUsed(list_resp, 'transactions/transaction_list.html')
        self.assertIn(tx, list(list_resp.context['transactions']))
        self.assertContains(list_resp, tx.codigo_referencia)
        self.assertContains(list_resp, self.cliente_linked.nombre)
        self.assertContains(list_resp, self.user_primary.username)

        detail_resp = user_client.get(reverse('transactions:detail', kwargs={'pk': tx.pk}))
        self.assertEqual(detail_resp.status_code, 200)

        # 2. Operador (grupo operator / staff) ve la orden en transaction_list.html y su detalle
        op_client = Client()
        op_client.force_login(self.operator_user)
        op_list_resp = op_client.get(reverse('transactions:list'))
        self.assertEqual(op_list_resp.status_code, 200)
        self.assertIn(tx, list(op_list_resp.context['transactions']))
        self.assertContains(op_list_resp, tx.codigo_referencia)

        op_detail_resp = op_client.get(reverse('transactions:detail', kwargs={'pk': tx.pk}))
        self.assertEqual(op_detail_resp.status_code, 200)

        # 3. Usuario ajeno NO ve la orden (aislamiento IDOR)
        other_client = Client()
        other_client.force_login(self.user_other)
        other_list_resp = other_client.get(reverse('transactions:list'))
        self.assertEqual(other_list_resp.status_code, 200)
        self.assertNotIn(tx, list(other_list_resp.context['transactions']))
        other_detail_resp = other_client.get(reverse('transactions:detail', kwargs={'pk': tx.pk}))
        self.assertEqual(other_detail_resp.status_code, 404)
