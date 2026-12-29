from app.services.reconciliation import reconcile


class ReconciliationAgent:
    name = "reconciliation"

    def run(self, case) -> dict:
        return reconcile(
            case.po_quantity,
            case.grn_quantity,
            case.invoice_quantity,
            case.unit_price,
            case.currency,
        )
