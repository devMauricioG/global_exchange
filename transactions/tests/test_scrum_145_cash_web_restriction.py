"""
Pruebas unitarias y de integración para SCRUM-145:
Restricción de efectivo en órdenes web y visibilidad clara de Kiosco Presencial para clientes.
"""

import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from customers.models import Cliente, CustomerUserAssignment
from payments.forms import PaymentMethodForm
from payments.models import EntidadFinanciera, PaymentMethod, ReceivingMethod
from rates.models import Currency, ExchangeRate
from transactions.forms import TransactionOrderForm
from transactions.models import Transaction

User = get_user_model()


class CashWebRestrictionAndKioskVisibilityTests(TestCase):
    """
    Verifica que el método EFECTIVO quede excluido en el canal web (formularios y vistas)
    y que los clientes visualicen claramente el acceso al Kiosco Presencial.
    """

    def setUp(self):
        self.client = Client()

        self.user = User.objects.create_user(
            username='cliente_web_145',
            email='cliente145@example.com',
            password='Password123!',
            is_staff=False,
            is_superuser=False,
        )
        self.staff_user = User.objects.create_user(
            username='operador_145',
            email='operador145@example.com',
            password='Password123!',
            is_staff=True,
            is_superuser=False,
        )

        self.cliente = Cliente.objects.create(
            nombre='Cliente Web Prueba',
            correo='cliente145@example.com',
            documento_ruc='4567890-1',
            segmentacion=Cliente.Segmentacion.MINORISTA,
            is_active=True,
        )
        CustomerUserAssignment.objects.create(
            customer=self.cliente,
            user=self.user,
            is_primary_representative=True,
            is_active=True,
        )

        self.banco = EntidadFinanciera.objects.create(
            nombre='Banco Prueba 145',
            tipo='BANCO',
            activo=True,
        )

        self.pm_transfer = PaymentMethod.objects.create(
            cliente=self.cliente,
            tipo_medio=PaymentMethod.TipoMedio.TRANSFERENCIA,
            entidad_bancaria=self.banco,
            tipo_cuenta_bancaria='AHORRO',
            numero_cuenta='12-345678-9',
            titular='Cliente Web Prueba',
            es_predeterminado=False,
            activo=True,
        )
        self.pm_cash = PaymentMethod.objects.create(
            cliente=self.cliente,
            tipo_medio=PaymentMethod.TipoMedio.EFECTIVO,
            entidad_bancaria=None,
            numero_cuenta='N/A',
            titular='Cliente Web Prueba',
            es_predeterminado=True,
            activo=True,
        )
        self.rm = ReceivingMethod.objects.create(
            cliente=self.cliente,
            entidad_bancaria=self.banco,
            tipo_cuenta='AHORRO',
            numero_cuenta='98-765432-1',
            titular='Cliente Web Prueba',
            es_predeterminado=True,
            activo=True,
        )

        self.pyg, _ = Currency.objects.get_or_create(
            code='PYG',
            defaults={'name': 'Guaraní Paraguayo', 'symbol': '₲', 'decimals': 0, 'is_active': True},
        )
        self.usd, _ = Currency.objects.get_or_create(
            code='USD',
            defaults={'name': 'Dólar Estadounidense', 'symbol': '$', 'decimals': 2, 'is_active': True},
        )
        ExchangeRate.objects.create(
            base_currency=self.usd,
            target_currency=self.pyg,
            buy_rate=Decimal('7850'),
            sell_rate=Decimal('7920'),
            is_active=True,
        )

    def test_payment_method_form_excludes_efectivo_choice_and_rejects_post(self):
        """PaymentMethodForm no ofrece EFECTIVO y rechaza su envío en el canal web."""
        form = PaymentMethodForm()
        choice_values = [val for val, _ in form.fields['tipo_medio'].choices]
        self.assertNotIn(PaymentMethod.TipoMedio.EFECTIVO, choice_values)
        self.assertIn(PaymentMethod.TipoMedio.TRANSFERENCIA, choice_values)

        invalid_form = PaymentMethodForm(data={
            'tipo_medio': PaymentMethod.TipoMedio.EFECTIVO,
            'numero_cuenta': 'N/A',
            'titular': 'Cliente Web Prueba',
            'activo': True,
        })
        self.assertFalse(invalid_form.is_valid())
        self.assertIn('tipo_medio', invalid_form.errors)

    def test_payment_method_create_page_hides_efectivo_card_and_shows_kiosk_link(self):
        """GET /payments/crear/ no muestra la tarjeta de Efectivo y enlaza al Kiosco Presencial."""
        self.client.force_login(self.user)
        response = self.client.get(reverse('payments:paymentmethod-create'))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'data-value="EFECTIVO"')
        self.assertContains(response, reverse('kiosk:home'))
        self.assertContains(response, 'Kiosco Presencial')

    def test_payment_method_api_rejects_efectivo_creation(self):
        """POST /payments/api/ rechaza el alta de medio de pago EFECTIVO desde web."""
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('payments:paymentmethod-api-list'),
            data=json.dumps({
                'tipo_medio': PaymentMethod.TipoMedio.EFECTIVO,
                'numero_cuenta': 'N/A',
                'titular': 'Cliente Web Prueba',
                'activo': True,
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)

    def test_transaction_order_form_excludes_efectivo_queryset_and_rejects_id(self):
        """TransactionOrderForm excluye medios EFECTIVO del queryset y rechaza su ID."""
        form = TransactionOrderForm(cliente=self.cliente)
        qs_ids = list(form.fields['medio_pago_origen'].queryset.values_list('id', flat=True))
        self.assertIn(self.pm_transfer.id, qs_ids)
        self.assertNotIn(self.pm_cash.id, qs_ids)

        invalid_form = TransactionOrderForm(
            data={
                'base_currency_code': 'USD',
                'target_currency_code': 'PYG',
                'amount': '100',
                'operation_type': 'BUY',
                'is_source_base': True,
                'medio_pago_origen': self.pm_cash.id,
                'medio_acreditacion_destino': self.rm.id,
            },
            cliente=self.cliente,
        )
        self.assertFalse(invalid_form.is_valid())
        self.assertIn('medio_pago_origen', invalid_form.errors)

    def test_transaction_create_view_ignores_efectivo_default_and_shows_kiosk_link(self):
        """GET /transactions/create/ no preselecciona EFECTIVO y muestra acceso a Kiosco."""
        self.client.force_login(self.user)
        url = f"{reverse('transactions:create')}?base=USD&target=PYG&amount=100&operation_type=BUY"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, f'value="{self.pm_cash.id}" selected')
        self.assertContains(response, reverse('kiosk:home'))
        self.assertContains(response, 'Kiosco Presencial')

    def test_transaction_confirm_view_blocks_efectivo_order(self):
        """POST /transactions/confirm/ rechaza una orden con medio EFECTIVO."""
        self.client.force_login(self.user)
        initial_count = Transaction.objects.count()
        response = self.client.post(
            reverse('transactions:confirm'),
            data={
                'base_currency_code': 'USD',
                'target_currency_code': 'PYG',
                'amount': '100',
                'operation_type': 'BUY',
                'is_source_base': 'true',
                'medio_pago_origen': self.pm_cash.id,
                'medio_acreditacion_destino': self.rm.id,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Transaction.objects.count(), initial_count)

    def test_transaction_create_api_rejects_efectivo_payment_method(self):
        """POST /transactions/api/create/ rechaza explícitamente medios EFECTIVO."""
        self.client.force_login(self.user)
        initial_count = Transaction.objects.count()
        response = self.client.post(
            reverse('transactions:api_create'),
            data=json.dumps({
                'base_currency_code': 'USD',
                'target_currency_code': 'PYG',
                'amount': '100',
                'operation_type': 'BUY',
                'is_source_base': True,
                'medio_pago_id': self.pm_cash.id,
                'medio_acreditacion_id': self.rm.id,
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        payload = response.json()
        self.assertFalse(payload['success'])
        self.assertIn('efectivo', payload['error'].lower())
        self.assertEqual(Transaction.objects.count(), initial_count)

    def test_client_home_and_menu_show_kiosk_presencial_banner_and_link(self):
        """El cliente autenticado ve el banner y el enlace al Kiosco Presencial."""
        self.client.force_login(self.user)
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('kiosk:home'))
        self.assertContains(response, 'Kiosco de Autoservicio Presencial')
        self.assertContains(response, 'Kiosco Presencial')

    def test_staff_home_hides_client_kiosk_banner(self):
        """El personal staff mantiene el enlace en navbar pero no ve el banner exclusivo de cliente."""
        self.client.force_login(self.staff_user)
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('kiosk:home'))
        self.assertNotContains(response, 'Ir al Kiosco →')
