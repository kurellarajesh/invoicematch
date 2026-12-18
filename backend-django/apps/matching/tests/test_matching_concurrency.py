"""Regression test: concurrent matching of two invoices against the same PO line must not double-bill."""
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connections

from apps.invoices.models import Invoice
from apps.invoices.repositories import InvoiceRepository
from apps.matching.services import MatchingService

INV = "/api/v1/invoices/"


@pytest.mark.django_db(transaction=True)
def test_two_invoices_for_the_same_goods_cannot_both_match(clerk, as_user, invoice_payload):
    c = as_user(clerk)
    first = c.post(INV, invoice_payload, format="json").json()
    second = c.post(INV, {**invoice_payload, "invoice_number": "INV-1002"}, format="json").json()

    def run(invoice_id):
        try:
            return MatchingService.run(InvoiceRepository.get(invoice_id), actor=clerk).status
        finally:
            connections.close_all()  # each worker thread owns its own database connection

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = sorted(pool.map(run, [first["id"], second["id"]]))

    # Exactly one invoice gets the goods; the other is flagged. Never both MATCHED.
    assert outcomes == [Invoice.Status.EXCEPTION, Invoice.Status.MATCHED]
