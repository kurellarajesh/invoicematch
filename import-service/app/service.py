import asyncio
import logging
from collections import defaultdict

from app.django_client import DjangoApiClient, InvoiceRejected, UpstreamUnavailable
from app.schemas import ImportReport, InvoiceDraft, InvoiceOutcome, ParseResult

logger = logging.getLogger(__name__)


class ImportService:
    def __init__(self, client: DjangoApiClient, max_concurrency: int = 5):
        self._client = client
        self._semaphore = asyncio.Semaphore(max_concurrency)  # never flood Django with unbounded parallel calls

    async def _create_one(self, draft: InvoiceDraft, token: str) -> tuple:
        """Returns (outcome, upstream_down). Creation is safe to run concurrently."""
        async with self._semaphore:
            try:
                created = await self._client.create_invoice(draft.to_payload(), token)
            except InvoiceRejected as exc:
                return InvoiceOutcome(invoice_number=draft.invoice_number, status="failed", errors=[str(exc)]), False
            except UpstreamUnavailable as exc:
                return InvoiceOutcome(invoice_number=draft.invoice_number, status="failed", errors=[str(exc)]), True
            return InvoiceOutcome(invoice_number=draft.invoice_number, status="created", invoice_id=created["id"]), False

    async def _match_in_order(self, outcomes: list, token: str) -> None:
        """Match the invoices of ONE purchase order sequentially, in file order.

        Matching is order-sensitive: the first invoice to be matched claims the received goods and later
        invoices for the same PO line are measured against what is left. Running them concurrently would make
        the result depend on network timing, so the file order decides instead.
        """
        for outcome in outcomes:
            async with self._semaphore:
                try:
                    matched = await self._client.match_invoice(outcome.invoice_id, token)
                    outcome.match_status = matched["invoice"]["status"]
                except (InvoiceRejected, UpstreamUnavailable) as exc:
                    outcome.errors.append(f"Invoice was created, but matching failed: {exc}")

    async def run(self, parsed: ParseResult, token: str, *, auto_match: bool = False) -> ImportReport:
        pairs = await asyncio.gather(*(self._create_one(d, token) for d in parsed.valid))
        if pairs and all(down for _, down in pairs):
            raise UpstreamUnavailable("The invoice API is unreachable.")

        if auto_match:
            by_po = defaultdict(list)  # different POs are independent, so they can be matched in parallel
            for draft, (outcome, _) in zip(parsed.valid, pairs):
                if outcome.status == "created":
                    by_po[draft.purchase_order].append(outcome)
            await asyncio.gather(*(self._match_in_order(group, token) for group in by_po.values()))

        results = [outcome for outcome, _ in pairs]
        results += [InvoiceOutcome(invoice_number=f.invoice_number, status="failed", errors=f.errors) for f in parsed.invalid]
        created = sum(1 for r in results if r.status == "created")
        logger.info("Import finished: %d created, %d failed", created, len(results) - created)
        return ImportReport(total_invoices=len(results), created=created, failed=len(results) - created, results=results)
