"""Deterministic synthetic storefront receipts for the operator walkthrough."""
from datetime import date, timedelta

from .adapters import canonical

TENANT = "demo-merchant-01"
FIRST_RECORD = "web-80401"
BATCHES = 36


def reference(i):
    return f"TXN-{80401+i}", f"STL-{7401+i}"


def examples(through: date):
    """Return events and independently specified outcomes for 30 UTC dates.

    One half-month of simple days followed by busier, varied examples. The
    window ends on a completed UTC day. Input amounts are integer paise.
    """
    rows, payments, payouts = [], {}, {}
    for i in range(BATCHES):
        payment, batch = reference(i)
        serial = str(80401+i)
        order, capture, declaration = "web-"+serial, "psp-"+serial, "batch-"+serial
        day = i if i < 18 else 18+(i-18)*2//3
        placed = through - timedelta(days=29-day)
        timestamp = f"{placed.isoformat()}T{9 + i%6:02d}:{(i*7)%60:02d}:00Z"
        gross = (11400 + (i*7919 + i*i*13) % 48500)*100 + (i*25)%100
        fee = (gross*17 + 500)//1000
        net = gross-fee
        order_minor = gross+25000 if i in (4,13,22,32) else gross
        payments[payment] = "MATCHED" if gross == order_minor else "AMOUNT_MISMATCH"
        rows.extend((
            canonical(TENANT, "MERCHANT", "ORDER_CREATED", order, order_minor,
                      occurred=timestamp, orderRef=order, paymentRef=payment),
            canonical(TENANT, "PROCESSOR", "CAPTURE", capture, gross,
                      occurred=timestamp, orderRef=order, paymentRef=payment, payoutRef=batch),
            canonical(TENANT, "PROCESSOR", "PROCESSING_FEE", "fee-"+serial, fee,
                      occurred=timestamp, relatedRecordRef=capture, paymentRef=payment, payoutRef=batch),
            canonical(TENANT, "PROCESSOR", "PAYOUT_DECLARED", declaration, net,
                      occurred=timestamp, payoutRef=batch),
        ))
        if i in (14,33):
            payouts[batch] = "PENDING"
            continue
        if i in (11,26):
            rows.append(canonical(TENANT, "BANK", "SOURCE_WINDOW_CLOSED", "close-"+serial, 0,
                                  occurred=timestamp, payoutRef=batch))
            payouts[batch] = "MISSING_BANK"
            continue
        # Explicit two-part settlement and a genuine ambiguous pair have
        # identical amounts, but only the split names a common declaration.
        split, ambiguous = i in (6,24,35), i in (17,30)
        shortfall = 12500 if i in (9,20,31) else 0
        actual = net-shortfall
        parts = [net//3, net-net//3] if split or ambiguous else [actual]
        for index, part in enumerate(parts,1):
            rows.append(canonical(TENANT, "BANK", "BANK_SETTLEMENT", f"credit-{serial}-{index}", part,
                                  occurred=timestamp, payoutRef=batch, relatedRecordRef=None if ambiguous else declaration))
        if shortfall:
            rows.append(canonical(TENANT, "BANK", "SOURCE_WINDOW_CLOSED", "close-"+serial, 0,
                                  occurred=timestamp, payoutRef=batch))
        payouts[batch] = "AMBIGUOUS" if ambiguous else "AMOUNT_MISMATCH" if shortfall else "MATCHED"
    return rows, payments, payouts
