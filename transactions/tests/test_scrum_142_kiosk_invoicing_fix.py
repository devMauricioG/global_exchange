"""
Pruebas Unitarias y de Integración para SCRUM-142:
- Estabilización del botón Confirmar Operación en Kiosco (/kiosk/api/transact/).
- Emisión resiliente vía MockInvoiceProvider y fallback con savepoints atómicos
  en TransactionService.emit_invoice_for_transaction / process_cash_payment.
- Formato ESI v01 para FacturaSegura TEST (dEst=001, dPunExp=003, dNumDoc de 7 dígitos
  con ceros iniciales y rango autorizado 0000228-0000239).
"""

from decimal import Decimal
import json
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.cash.models import CashMovement, CashRegister, CashRegisterStatus, CashShift
from apps.cash.services import CashService
from apps.invoicing.exceptions import InvoiceProviderError, InvoiceValidationError, LiveModeDisabledError
from apps.invoicing.models import FacturaElectronica
from apps.invoicing.providers import (
    FacturaSeguraProvider,
    MockInvoiceProvider,
    reset_invoice_provider,
    set_invoice_provider,
)
from apps.invoicing.providers.mock import build_de_payload_from_transaction
from customers.models import Cliente
from payments.models import EntidadFinanciera, PaymentMethod, ReceivingMethod
from rates.models import Currency, ExchangeRate, SegmentCommission
from transactions.models import ElectronicInvoice, FacturaSeguraConfig, Transaction
from transactions.services import TransactionService

User = get_user_model()


class Scrum142KioskAndInvoiceStabilizationTests(TestCase):
    """Suite de pruebas para SCRUM-142 (0 llamadas HTTP reales)."""

    def setUp(self):
        self.client = Client()
        cfg = FacturaSeguraConfig.get_config()
        cfg.total_quota = 500
        cfg.used_quota = 0
        cfg.test_quota_reserved = 10
        cfg.test_quota_used = 0
        cfg.save()

        self.cashier = User.objects.create_user(
            username='cajero_142',
            email='cajero142@test.com',
            password='Password123!',
            is_staff=True,
        )
        self.pyg = Currency.objects.create(code='PYG', name='Guaraní Paraguayo', symbol='Gs', decimals=0, is_active=True)
        self.usd = Currency.objects.create(code='USD', name='Dólar Estadounidense', symbol='$', decimals=2, is_active=True)
        self.rate = ExchangeRate.objects.create(
            base_currency=self.usd,
            target_currency=self.pyg,
            buy_rate=Decimal('7800.00'),
            sell_rate=Decimal('7900.00'),
            valid_from=timezone.now() - timezone.timedelta(days=1),
            is_active=True,
        )
        SegmentCommission.objects.create(
            segment=Cliente.Segmentacion.MINORISTA,
            commission_percentage=Decimal('0.00'),
            fixed_fee=Decimal('0.00'),
            spread_discount_percentage=Decimal('0.00'),
            is_active=True,
        )
        self.cliente = Cliente.objects.create(
            nombre='Cliente Prueba Kiosco 142',
            documento_ruc='4567890-1',
            correo='cliente142@test.com',
            segmentacion=Cliente.Segmentacion.MINORISTA,
            is_active=True,
        )
        self.entidad = EntidadFinanciera.objects.create(
            nombre='Caja Kiosco Central',
            tipo=EntidadFinanciera.TipoEntidad.BANCO,
            activo=True,
        )
        self.medio_pago = PaymentMethod.objects.create(
            cliente=self.cliente,
            tipo_medio=PaymentMethod.TipoMedio.EFECTIVO,
            entidad_bancaria=self.entidad,
            numero_cuenta='VENTANILLA-KIOSK',
            titular=self.cliente.nombre,
            activo=True,
        )
        self.medio_acred = ReceivingMethod.objects.create(
            cliente=self.cliente,
            entidad_bancaria=self.entidad,
            tipo_cuenta=ReceivingMethod.TipoCuenta.AHORRO,
            numero_cuenta='VENTANILLA-KIOSK',
            titular=self.cliente.nombre,
            activo=True,
        )

    def tearDown(self):
        reset_invoice_provider()

    @override_settings(FACTURA_SEGURA_LIVE_ENABLED=False)
    def test_kiosk_transact_uses_mock_provider_immediately_without_connection_error(self):
        """
        Verifica que en modo local (MockInvoiceProvider) /kiosk/api/transact/ devuelva
        HTTP 200 inmediato, cree FacturaElectronica (simulada) + ElectronicInvoice KuDE,
        y no dispare errores de conexión.
        """
        response = self.client.post(reverse('kiosk:api_transact'), {
            'source_currency': 'PYG',
            'target_currency': 'USD',
            'amount': '790000',
            'amount_mode': 'source',
            'customer_id': self.cliente.id,
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['es_simulada'])
        self.assertFalse(data['invoice_fallback'])
        self.assertEqual(len(data['cdc']), 44)

        tx = Transaction.objects.get(id=data['transaction_id'])
        self.assertTrue(FacturaElectronica.objects.filter(transaction=tx, es_simulada=True).exists())
        self.assertTrue(ElectronicInvoice.objects.filter(transaction=tx).exists())
        self.assertEqual(tx.factura_sifen.cdc, tx.factura_electronica.cdc)

    def test_kiosk_transact_recovers_with_mock_fallback_when_primary_provider_fails(self):
        """
        Si el proveedor principal lanza una excepción (error PAC o falla DB/IntegrityError),
        el savepoint aísla el fallo y MockInvoiceProvider emite el comprobante sin error 500.
        """
        register = CashRegister.objects.create(
            register_code='CAJA-KIOSK-142',
            name='Ventanilla Kiosco 142',
            branch_name='Casa Central',
            status=CashRegisterStatus.CLOSED,
            is_active=True,
        )
        shift = CashService.open_shift(
            cash_register=register,
            cashier=self.cashier,
            initial_balances={'PYG': '5000000', 'USD': '1000'},
        )

        failing_provider = MagicMock(spec=MockInvoiceProvider)
        failing_provider.emitir_factura.side_effect = InvoiceProviderError('Timeout simulado de red PAC')
        set_invoice_provider(failing_provider)

        response = self.client.post(reverse('kiosk:api_transact'), {
            'source_currency': 'PYG',
            'target_currency': 'USD',
            'amount': '790000',
            'amount_mode': 'source',
            'customer_id': self.cliente.id,
            'shift_id': shift.id,
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['invoice_fallback'])
        self.assertTrue(data['es_simulada'])
        self.assertEqual(len(data['cdc']), 44)

        tx = Transaction.objects.get(id=data['transaction_id'])
        self.assertEqual(tx.estado, Transaction.Estado.COMPLETADA)
        self.assertEqual(CashMovement.objects.filter(transaction=tx, shift=shift).count(), 2)
        self.assertTrue(ElectronicInvoice.objects.filter(transaction=tx).exists())
        self.assertTrue(FacturaElectronica.objects.filter(transaction=tx, es_simulada=True).exists())

    def test_process_cash_payment_does_not_poison_atomic_on_db_invoice_error(self):
        """
        Verifica que si el primer proveedor provoca un IntegrityError en BD dentro de
        process_cash_payment, el savepoint evite TransactionManagementError y complete
        la liquidación con el respaldo simulado.
        """
        register = CashRegister.objects.create(
            register_code='CAJA-142-DB',
            name='Caja DB Test',
            branch_name='Casa Central',
            status=CashRegisterStatus.CLOSED,
            is_active=True,
        )
        shift = CashService.open_shift(
            cash_register=register,
            cashier=self.cashier,
            initial_balances={'PYG': '5000000', 'USD': '1000'},
        )

        tx = Transaction.objects.create(
            cliente=self.cliente,
            usuario=self.cashier,
            tipo_operacion=Transaction.TipoOperacion.COMPRA,
            base_currency=self.usd,
            target_currency=self.pyg,
            exchange_rate=self.rate,
            tasa_base=Decimal('7900.00'),
            comision_segmento=Decimal('0.00'),
            tasa_neta=Decimal('7900.00'),
            monto_origen=Decimal('790000'),
            monto_destino=Decimal('100.00'),
            medio_pago_origen=self.medio_pago,
            medio_acreditacion_destino=self.medio_acred,
            estado=Transaction.Estado.PENDIENTE,
        )

        db_failing_provider = MagicMock(spec=MockInvoiceProvider)

        def explode_after_query(*args, **kwargs):
            # Simula un IntegrityError real dentro del bloque atómico del provider
            raise IntegrityError('duplicate key value violates unique constraint')

        db_failing_provider.emitir_factura.side_effect = explode_after_query
        set_invoice_provider(db_failing_provider)

        completed_tx = TransactionService.process_cash_payment(
            transaction_obj=tx,
            shift=shift,
            cashier=self.cashier,
            emitir_factura=True,
            currency_in=self.pyg,
            currency_out=self.usd,
        )
        self.assertEqual(completed_tx.estado, Transaction.Estado.COMPLETADA)
        self.assertEqual(CashMovement.objects.filter(transaction=completed_tx).count(), 2)
        self.assertTrue(ElectronicInvoice.objects.filter(transaction=completed_tx).exists())
        self.assertTrue(FacturaElectronica.objects.filter(transaction=completed_tx, es_simulada=True).exists())

    @override_settings(
        FACTURA_SEGURA_LIVE_ENABLED=True,
        FACTURA_SEGURA_API_URL='https://apitest.facturasegura.com.py',
        FACTURA_SEGURA_TOKEN='token-test-equipo8',
        FACTURA_SEGURA_EMISOR_RUC='80099999',
        FACTURA_SEGURA_EMISOR_DV='1',
        FACTURA_SEGURA_EMISOR_TIMBRADO='12345678',
        FACTURA_SEGURA_EMISOR_EST='001',
        FACTURA_SEGURA_EMISOR_PUN_EXP='003',
        FACTURA_SEGURA_FE_DOC_MIN=228,
        FACTURA_SEGURA_FE_DOC_MAX=239,
    )
    def test_facturasegura_test_range_7_digit_dnumdoc_and_headers(self):
        """
        Verifica que el payload para FacturaSegura TEST utilice dEst='001', dPunExp='003',
        dNumDoc de 7 dígitos con ceros iniciales en el rango 0000228-0000239 y
        envíe el header Authentication-Token sin llamadas reales de red.
        """
        tx = Transaction.objects.create(
            cliente=self.cliente,
            usuario=self.cashier,
            tipo_operacion=Transaction.TipoOperacion.VENTA,
            base_currency=self.usd,
            target_currency=self.pyg,
            exchange_rate=self.rate,
            tasa_base=Decimal('7800.00'),
            comision_segmento=Decimal('0.00'),
            tasa_neta=Decimal('7800.00'),
            monto_origen=Decimal('100.00'),
            monto_destino=Decimal('780000'),
            medio_pago_origen=self.medio_pago,
            medio_acreditacion_destino=self.medio_acred,
            estado=Transaction.Estado.COMPLETADA,
        )

        payload_1 = build_de_payload_from_transaction(tx, doc_type='1', use_configured_range=True)
        self.assertEqual(payload_1['dEst'], '001')
        self.assertEqual(payload_1['dPunExp'], '003')
        self.assertEqual(payload_1['dNumDoc'], '0000228')
        self.assertEqual(len(payload_1['dNumDoc']), 7)

        captured_headers = []
        captured_docs = []

        def mock_urlopen(req, timeout=15):
            url = req.get_full_url()
            cm = MagicMock()
            if 'misife00/v1/esi' in url and req.method == 'POST':
                captured_headers.append(req.get_header('Authentication-token'))
                req_json = json.loads(req.data.decode('utf-8'))
                de_obj = req_json['params']['DE']
                if req_json['operation'] == 'generar_de':
                    captured_docs.append(de_obj['dNumDoc'])
                    cm.read.return_value = json.dumps({
                        'code': 0,
                        'description': 'OK',
                        'operation_info': {'id': 'op-live-test-1'},
                        'results': [{'CDC': '01800999991001003000022822026120211234567890'}],
                    }).encode('utf-8')
                else:
                    cm.read.return_value = json.dumps({
                        'code': 0,
                        'description': 'OK',
                        'results': [{'DE': de_obj}],
                    }).encode('utf-8')
            elif 'dwn_kude' in url:
                cm.read.return_value = b'%PDF-1.4 TEST_KUDE'
            elif 'dwn_xml' in url:
                cm.read.return_value = b'<rDE>TEST</rDE>'
            cm.__enter__.return_value = cm
            return cm

        provider = FacturaSeguraProvider()
        with patch('urllib.request.urlopen', side_effect=mock_urlopen):
            resp = provider.emitir_factura(tx, is_test=True)

        self.assertEqual(resp.numero_factura, '001-003-0000228')
        self.assertFalse(resp.es_simulada)
        self.assertEqual(captured_docs, ['0000228'])
        self.assertIn('token-test-equipo8', captured_headers)

        # Persistir primera factura real simulada y verificar que la siguiente tome 0000229
        FacturaElectronica.objects.create(
            transaction=tx,
            cdc=resp.cdc,
            numero_factura=resp.numero_factura,
            ruc_receptor='4567890-1',
            monto_total=Decimal('780000'),
            moneda='PYG',
            es_simulada=False,
        )
        payload_2 = build_de_payload_from_transaction(tx, doc_type='1', use_configured_range=True)
        self.assertEqual(payload_2['dNumDoc'], '0000229')

    @override_settings(FACTURA_SEGURA_LIVE_ENABLED=False)
    def test_facturasegura_provider_blocks_transaction_when_live_disabled(self):
        """Verifica que FacturaSeguraProvider.emitir_factura(tx) respete LiveModeDisabledError."""
        tx = Transaction.objects.create(
            cliente=self.cliente,
            tipo_operacion=Transaction.TipoOperacion.COMPRA,
            base_currency=self.usd,
            target_currency=self.pyg,
            exchange_rate=self.rate,
            tasa_base=Decimal('7900.00'),
            comision_segmento=Decimal('0.00'),
            tasa_neta=Decimal('7900.00'),
            monto_origen=Decimal('790000'),
            monto_destino=Decimal('100.00'),
            medio_pago_origen=self.medio_pago,
            medio_acreditacion_destino=self.medio_acred,
            estado=Transaction.Estado.COMPLETADA,
        )
        provider = FacturaSeguraProvider()
        with self.assertRaises(LiveModeDisabledError):
            provider.emitir_factura(tx)

    def test_kiosk_template_uses_safe_json_parsing(self):
        """Verifica que la plantilla del Kiosco valide respuestas no-JSON sin asumir error de conexión."""
        response = self.client.get(reverse('kiosk:home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'JSON.parse(rawText)')
        self.assertNotContains(response, 'Ocurrió un error de conexión al emitir la factura electrónica.')
