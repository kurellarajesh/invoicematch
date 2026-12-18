import asyncio
import logging

from app.django_client import DjangoApiClient, InvoiceRejected, UpstreamUnavailable
from app.schemas import ImportReport, InvoiceDraft, InvoiceOutcome, ParseResult

logger = logging.getLogger(__name__)


class ImportService:
    def __init__(self, client: DjangoApiClient, max_concurrency: int = 5):
        self._client = client
        self._semaphore = asyncio.Semaphore(max_concurrency)  # never flood Django with unbounded parallel calls

    async def _import_one(self, draft: InvoiceDraft, token: str, auto_match: bool) -> tuple:
        """Returns (outcome, upstream_down)."""
        async with self._semaphore:
            try:
                created = await self._client.create_invoice(draft.to_payload(), token)
            except InvoiceRejected as exc:
                return InvoiceOutcome(invoice_number=draft.invoice_number, status="failed", errors=[str(exc)]), False
            except UpstreamUnavailable as exc:
                return InvoiceOutcome(invoice_number=draft.invoice_number, status="failed", errors=[str(exc)]), True

            outcome = InvoiceOutcome(invoice_number=draft.invoice_number, status="created", invoice_id=created["id"])
            if auto_match:
                try:
                    matched = await self._client.match_invoice(created["id"], token)
                    outcome.match_status = matched["invoice"]["status"]
                except (InvoiceRejected, UpstreamUnavailable) as exc:
                    outcome.errors.append(f"Invoice was created, but matching failed: {exc}")
            return outcome, False

    async def run(self, parsed: ParseResult, token: str, *, auto_match: bool = False) -> ImportReport:
        pairs = await asyncio.gather(*(self._import_one(d, token, auto_match) for d in parsed.valid))
        results = [outcome for outcome, _ in pairs]

        if pairs and all(down for _, down in pairs):
            raise UpstreamUnavailable("The invoice API is unreachable.")

        results += [
            InvoiceOutcome(invoice_number=f.invoice_number, status="failed", errors=f.errors) for f in parsed.invalid
        ]
        created = sum(1 for r in results if r.status == "created")
        logger.info("Import finished: %d created, %d failed", created, len(results) - created)
        return ImportReport(total_invoices=len(results), created=created, failed=len(results) - created, results=results)
