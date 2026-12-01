"""
Pruebas unitarias y de integración para SCRUM-146:
Eliminación física segura (sin vínculos) y baja lógica (is_active=False) cuando
existen transacciones, cuentas o asignaciones vinculadas al cliente.
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from customers.models import Cliente, CustomerUserAssignment
from payments.models import EntidadFinanciera, PaymentMethod, ReceivingMethod
from rates.models import Currency
from transactions.models import Transaction

User = get_user_model()


class SafeCustomerDeleteTests(TestCase):
    """
    Verifica que ClienteDeleteView y ClienteDetailAPIView ejecuten baja lógica
    (is_active=False) ante vínculos existentes evitando excepciones de clave foránea.
    """

    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_user(
            username='admin_delete_146',
            email='admin146@example.com',
            password='Password123!',
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(self.admin_user)

        self.pyg, _ = Currency.objects.get_or_create(
            code='PYG',
            defaults={'name': 'Guaraní Paraguayo', 'symbol': '₲', 'decimals': 0, 'is_active': True},
        )
        self.usd, _ = Currency.objects.get_or_create(
            code='USD',
            defaults={'name': 'Dólar Estadounidense', 'symbol': '$', 'decimals': 2, 'is_active': True},
        )
        self.banco = EntidadFinanciera.objects.create(
            nombre='Banco Prueba 146',
            tipo='BANCO',
            activo=True,
        )

    def test_delete_unlinked_cliente_performs_physical_delete(self):
        """Un cliente sin transacciones ni cuentas se elimina físicamente."""
        cliente = Cliente.objects.create(
            nombre='Cliente Sin Vínculos',
            correo='sinvinculos146@example.com',
            documento_ruc='9991111-1',
            segmentacion=Cliente.Segmentacion.MINORISTA,
            is_active=True,
        )

        get_resp = self.client.get(reverse('customers:cliente-delete', kwargs={'pk': cliente.pk}))
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, 'Sí, Eliminar Cliente')
        self.assertContains(get_resp, 'id="deleteCustomerForm"')

        post_resp = self.client.post(reverse('customers:cliente-delete', kwargs={'pk': cliente.pk}))
        self.assertRedirects(post_resp, reverse('customers:cliente-list'))
        self.assertFalse(Cliente.objects.filter(pk=cliente.pk).exists())

    def test_delete_cliente_with_transaction_performs_logical_inactivation(self):
        """Si el cliente tiene transacciones (PROTECT FK), se inactiva lógicamente sin error."""
        cliente = Cliente.objects.create(
            nombre='Cliente Con Transacción',
            correo='contx146@example.com',
            documento_ruc='8882222-2',
            segmentacion=Cliente.Segmentacion.MINORISTA,
            is_active=True,
        )
        pm = PaymentMethod.objects.create(
            cliente=cliente,
            tipo_medio=PaymentMethod.TipoMedio.TRANSFERENCIA,
            entidad_bancaria=self.banco,
            tipo_cuenta_bancaria='AHORRO',
            numero_cuenta='12-345678-9',
            titular='Cliente Con Transacción',
            activo=True,
        )
        rm = ReceivingMethod.objects.create(
            cliente=cliente,
            entidad_bancaria=self.banco,
            tipo_cuenta='AHORRO',
            numero_cuenta='98-765432-1',
            titular='Cliente Con Transacción',
            activo=True,
        )
        Transaction.objects.create(
            cliente=cliente,
            usuario=self.admin_user,
            tipo_operacion=Transaction.TipoOperacion.COMPRA,
            base_currency=self.usd,
            target_currency=self.pyg,
            monto_origen=Decimal('100.00'),
            monto_destino=Decimal('785000'),
            tasa_base=Decimal('7850.0000'),
            comision_segmento=Decimal('0'),
            tasa_neta=Decimal('7850.0000'),
            medio_pago_origen=pm,
            medio_acreditacion_destino=rm,
            estado=Transaction.Estado.COMPLETADA,
        )

        get_resp = self.client.get(reverse('customers:cliente-delete', kwargs={'pk': cliente.pk}))
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, 'Confirmar Baja Lógica')
        self.assertContains(get_resp, 'is_active = False')

        post_resp = self.client.post(reverse('customers:cliente-delete', kwargs={'pk': cliente.pk}))
        self.assertRedirects(post_resp, reverse('customers:cliente-list'))

        cliente.refresh_from_db()
        self.assertFalse(cliente.is_active)
        self.assertEqual(cliente.transacciones.count(), 1)

    def test_delete_cliente_with_only_payment_method_or_assignment_inactivates(self):
        """Si el cliente tiene cuentas o asignaciones vinculadas, se ejecuta baja lógica."""
        cliente = Cliente.objects.create(
            nombre='Cliente Con Cuenta',
            correo='concuenta146@example.com',
            documento_ruc='7773333-3',
            segmentacion=Cliente.Segmentacion.VIP,
            is_active=True,
        )
        CustomerUserAssignment.objects.create(
            customer=cliente,
            user=self.admin_user,
            is_primary_representative=True,
            is_active=True,
        )

        post_resp = self.client.post(reverse('customers:cliente-delete', kwargs={'pk': cliente.pk}))
        self.assertRedirects(post_resp, reverse('customers:cliente-list'))

        cliente.refresh_from_db()
        self.assertFalse(cliente.is_active)

    def test_api_delete_cliente_with_linked_records_inactivates_safely(self):
        """DELETE /customers/api/<pk>/ aplica baja lógica segura ante registros vinculados."""
        cliente = Cliente.objects.create(
            nombre='Cliente API Vinculado',
            correo='apivinculado146@example.com',
            documento_ruc='6664444-4',
            segmentacion=Cliente.Segmentacion.CORPORATIVO,
            is_active=True,
        )
        PaymentMethod.objects.create(
            cliente=cliente,
            tipo_medio=PaymentMethod.TipoMedio.EFECTIVO,
            numero_cuenta='N/A',
            titular='Cliente API Vinculado',
            activo=True,
        )

        resp = self.client.delete(reverse('customers:api-cliente-detail', kwargs={'pk': cliente.pk}))
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertFalse(payload['deleted_physically'])
        self.assertFalse(payload['is_active'])

        cliente.refresh_from_db()
        self.assertFalse(cliente.is_active)

    def test_api_delete_unlinked_cliente_deletes_physically(self):
        """DELETE /customers/api/<pk>/ elimina físicamente si no hay vínculos."""
        cliente = Cliente.objects.create(
            nombre='Cliente API Libre',
            correo='apilibre146@example.com',
            documento_ruc='5555555-5',
            segmentacion=Cliente.Segmentacion.MAYORISTA,
            is_active=True,
        )

        resp = self.client.delete(reverse('customers:api-cliente-detail', kwargs={'pk': cliente.pk}))
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertTrue(payload['deleted_physically'])
        self.assertFalse(Cliente.objects.filter(pk=cliente.pk).exists())
