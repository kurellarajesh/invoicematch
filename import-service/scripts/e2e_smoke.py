"""End-to-end smoke test: Django (MySQL) + import-service running together.

Prerequisites: Django on :8000, import-service on :8001, and three users already created
(clerk@, admin@, viewer@example.com with roles AP_CLERK, ADMIN, VIEWER and the password below).
"""
import csv
import io
import sys
from datetime import date

import httpx

DJANGO, IMPORTER, PASSWORD = "http://127.0.0.1:8000/api/v1", "http://127.0.0.1:8001", "Str0ng-Pass!42"


def login(email):
    r = httpx.post(f"{DJANGO}/auth/login/", json={"email": email, "password": PASSWORD})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access']}"}


def check(condition, message):
    print(("PASS  " if condition else "FAIL  ") + message)
    if not condition:
        sys.exit(1)


clerk = login("clerk@example.com")
vendor = httpx.post(f"{DJANGO}/vendors/", headers=clerk, json={"name": "E2E Supplies", "code": "E2E"}).json()
po = httpx.post(f"{DJANGO}/purchase-orders/", headers=clerk, json={"vendor": vendor["id"], "lines": [
    {"description": "Steel", "quantity": "100", "unit_price": "50.00"},
    {"description": "Cement", "quantity": "10", "unit_price": "400.00"}]}).json()
httpx.post(f"{DJANGO}/purchase-orders/{po['id']}/issue/", headers=clerk).raise_for_status()
httpx.post(f"{DJANGO}/goods-receipts/", headers=clerk, json={"purchase_order": po["id"], "lines": [
    {"po_line": l["id"], "quantity_received": l["quantity"]} for l in po["lines"]]}).raise_for_status()
l1, l2 = (l["id"] for l in po["lines"])

today = date.today().isoformat()
buf = io.StringIO()
w = csv.writer(buf)
w.writerow(["invoice_number", "purchase_order_id", "invoice_date", "tax_amount", "po_line_id", "quantity", "unit_price"])
w.writerows([
    ["E2E-1", po["id"], today, "0", l1, "100", "50.00"],          # clean: should MATCH
    ["E2E-1", po["id"], today, "0", l2, "10", "400.00"],
    ["E2E-2", po["id"], today, "0", l1, "5", "80.00"],            # price variance + over-billing: EXCEPTION
    ["E2E-3", po["id"], "15/01/2026", "0", l1, "1", "50.00"],     # bad date: rejected locally
])
resp = httpx.post(f"{IMPORTER}/v1/imports/invoices", params={"auto_match": "true"}, headers=clerk,
                  files={"file": ("invoices.csv", buf.getvalue().encode(), "text/csv")})
print(resp.status_code, resp.json())
check(resp.status_code == 200, "import endpoint answered 200")
report = {r["invoice_number"]: r for r in resp.json()["results"]}
check(report["E2E-1"]["status"] == "created" and report["E2E-1"]["match_status"] == "MATCHED", "E2E-1 created and MATCHED")
check(report["E2E-2"]["match_status"] == "EXCEPTION", "E2E-2 created and flagged as EXCEPTION")
check(report["E2E-3"]["status"] == "failed" and "invoice_date" in report["E2E-3"]["errors"][0], "E2E-3 rejected by CSV validation")

inv = httpx.get(f"{DJANGO}/invoices/", headers=clerk, params={"search": "E2E"}).json()
check(inv["count"] == 2, "Django holds the 2 imported invoices")
hist = httpx.get(f"{DJANGO}/invoices/{report['E2E-1']['invoice_id']}/history/", headers=clerk).json()
check(hist[0]["actor_email"] == "clerk@example.com", "audit log attributes the import to the real user")

viewer_login = httpx.post(f"{DJANGO}/auth/login/", json={"email": "viewer@example.com", "password": PASSWORD}).json()
denied = httpx.post(f"{IMPORTER}/v1/imports/invoices", headers={"Authorization": f"Bearer {viewer_login['access']}"},
                    files={"file": ("a.csv", b"x", "text/csv")})
check(denied.status_code == 403, "viewer is denied by the import service")
print("ALL END-TO-END CHECKS PASSED")
