"""
Suite de pruebas para SCRUM-141: Acta de Arqueo y Cierre de Caja imprimible.

Verifica:
- El acta solo se genera para turnos cerrados.
- Contenido: saldos por divisa, ajustes registrados, desglose de billetes y firmas.
- Ajustes de apertura y diferencias de cierre listados, con referencia al turno previo.
- Un cajero no accede al acta de un turno ajeno.
"""

from django.contrib.auth.models import Group
from django.urls import reverse

from ..forms import BlindReconciliationForm
from ..models import AjusteCaja, ShiftStatus
from ..services import CashService
from .test_scrum_140 import SCRUM140TestBase, User


class ShiftActTests(SCRUM140TestBase):

    def test_act_requires_closed_shift(self) -> None:
        shift = self._open()
        res = self._client(self.cajero).get(reverse('cash:shift_receipt', args=[shift.pk]))
        self.assertRedirects(res, reverse('cash:shift_detail', args=[shift.pk]), fetch_redirect_response=False)

    def test_act_contents_for_reconciled_shift(self) -> None:
        shift = self._open()
        form = BlindReconciliationForm(shift=shift, data={
            f'denom_{self.usd_100.pk}': '5',
            'counted_PYG': '1000000',
        })
        self.assertTrue(form.is_valid(), form.errors)
        form.save(closed_by=self.operador)
        res = self._client(self.cajero).get(reverse('cash:shift_receipt', args=[shift.pk]))
        self.assertEqual(res.status_code, 200)
        self.assertTemplateUsed(res, 'cash/cash_shift_act.html')
        for text in ('ACTA DE ARQUEO Y CIERRE DE CAJA', 'ARQUEO CUADRADO', 'Ajustes registrados',
                     'Cajero', 'Tesorería', shift.shift_number, 'PYG', 'USD'):
            self.assertContains(res, text)
        usd_rows = next(b for b in res.context['denomination_breakdown'] if b['code'] == 'USD')
        self.assertIn('100', str(usd_rows))

    def test_act_lists_closing_difference_and_opening_adjustment(self) -> None:
        previous = self._close(self._open(), {'PYG': 990000, 'USD': 500})
        self.assertEqual(previous.status, ShiftStatus.DISCREPANCY)
        shift = self._open(adjustment_reason='DOTACION_PARCIAL')
        self.assertTrue(AjusteCaja.objects.filter(shift=shift).exists())
        self._close(shift, {'PYG': 1000000, 'USD': 480})

        data = CashService.get_shift_act_data(shift)
        self.assertEqual(data['previous_shift'], previous)
        self.assertTrue(data['has_adjustments'])
        self.assertEqual([ln['code'] for ln in data['closing_differences']], ['USD'])

        res = self._client(self.operador).get(reverse('cash:shift_receipt', args=[shift.pk]))
        self.assertContains(res, 'CERRADO CON DIFERENCIAS')
        self.assertContains(res, previous.shift_number)

    def test_cashier_cannot_see_other_cashier_act(self) -> None:
        other = User.objects.create_user(username='cajero_141_b', password='Password123!')
        other.groups.add(Group.objects.get(name='cajero'))
        shift = self._close(self._open(), {'PYG': 1000000, 'USD': 500})
        res = self._client(other).get(reverse('cash:shift_receipt', args=[shift.pk]))
        self.assertNotEqual(res.status_code, 200)
