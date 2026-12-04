"""
Utilidades compartidas para pruebas unitarias aisladas con mocks (SCRUM-153).

Las suites de SCRUM-153 heredan de :class:`django.test.SimpleTestCase`, que bloquea
cualquier consulta a la base de datos: si un test toca el ORM sin haberlo mockeado,
falla de inmediato. Esto garantiza que cada prueba ejercita **solo** la lógica de
negocio del servicio bajo prueba.
"""

from types import SimpleNamespace
from typing import Any, Iterable
from unittest.mock import MagicMock, patch

from django.db import transaction as django_transaction


class NoDbAtomicMixin:
    """
    Neutraliza ``transaction.atomic`` para poder invocar servicios decorados con
    ``@db_transaction.atomic`` dentro de un ``SimpleTestCase`` (sin conexión a BD).
    """

    def setUp(self) -> None:
        super().setUp()
        for attr in ('__enter__', '__exit__'):
            patcher = patch.object(
                django_transaction.Atomic,
                attr,
                lambda *args, **kwargs: None,
            )
            patcher.start()
            self.addCleanup(patcher.stop)


def queryset_mock(items: Iterable[Any] = (), **attrs: Any) -> MagicMock:
    """
    Crea un mock encadenable que imita un ``QuerySet``.

    ``filter``/``exclude``/``select_related``/``order_by``/... devuelven el mismo mock;
    ``first()``, ``exists()``, ``count()`` e iteración se derivan de ``items``.
    """
    items = list(items)
    qs = MagicMock(name='QuerySet')
    for method in (
        'filter', 'exclude', 'select_related', 'prefetch_related',
        'order_by', 'select_for_update', 'all', 'distinct', 'annotate',
    ):
        getattr(qs, method).return_value = qs
    qs.first.return_value = items[0] if items else None
    qs.exists.return_value = bool(items)
    qs.count.return_value = len(items)
    qs.__iter__.side_effect = lambda: iter(items)
    qs.__len__.side_effect = lambda: len(items)
    for key, value in attrs.items():
        setattr(qs, key, value)
    return qs


def fake_currency(code: str, pk: int = 1) -> SimpleNamespace:
    """Divisa en memoria con los atributos que consumen los servicios."""
    return SimpleNamespace(id=pk, pk=pk, code=code, decimal_places=2)
