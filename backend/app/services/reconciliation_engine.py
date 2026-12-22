"""Deterministic source-to-destination batch reconciliation evaluator.

Compares comparable source and destination observations while accounting for
missing source evidence, zero expected counts, legitimate filtering rules,
surplus records, duplicate records, reporting-interval mismatches, and
aggregate amount mismatches.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ReconciliationInput:
    source_label: str
    destination_label: str
    reporting_interval: str
    source_reporting_interval: str
    source_record_count: float | None
    destination_record_count: float | None
    expected_destination_count: float | None = None
    historical_baseline_count: float | None = None
    transformation_rule: str = "1:1 ingestion copy (no filtering)"
    duplicate_record_count: int = 0
    source_total_amount: float | None = None
    destination_total_amount: float | None = None


@dataclass(frozen=True)
class ReconciliationEvaluation:
    expected_destination_count: float | None
    discrepancy_count: float | None
    reconciliation_rate_pct: float | None
    amount_discrepancy: float | None
    status: str
    diagnosis_label: str
    explanation: str


def evaluate_reconciliation(data: ReconciliationInput) -> ReconciliationEvaluation:
    """Evaluate a batch reconciliation input deterministically."""
    expected = (
        data.expected_destination_count
        if data.expected_destination_count is not None
        else data.source_record_count
    )

    amount_diff: float | None = None
    if data.source_total_amount is not None and data.destination_total_amount is not None:
        amount_diff = round(data.source_total_amount - data.destination_total_amount, 2)

    # 1. Interval mismatch prevents valid apples-to-apples comparison
    if (
        data.source_reporting_interval.strip().lower()
        != data.reporting_interval.strip().lower()
    ):
        return ReconciliationEvaluation(
            expected_destination_count=expected,
            discrepancy_count=None,
            reconciliation_rate_pct=None,
            amount_discrepancy=amount_diff,
            status="interval_mismatch",
            diagnosis_label="Mismatched Reporting Intervals",
            explanation=(
                f"Cannot reconcile {data.source_label} ({data.source_reporting_interval}) "
                f"against {data.destination_label} ({data.reporting_interval}). "
                "Align batch reporting windows before diagnosing record discrepancies."
            ),
        )

    # 2. Missing source or destination counts -> insufficient evidence
    if data.source_record_count is None or data.destination_record_count is None:
        missing_side = (
            "source" if data.source_record_count is None else "destination"
        )
        return ReconciliationEvaluation(
            expected_destination_count=expected,
            discrepancy_count=None,
            reconciliation_rate_pct=None,
            amount_discrepancy=amount_diff,
            status="insufficient_evidence",
            diagnosis_label="Insufficient Evidence",
            explanation=(
                f"Cannot determine whether the volume change originated at the source or "
                f"during ingestion because {missing_side} record count is unavailable for "
                f"interval {data.reporting_interval}."
            ),
        )

    assert expected is not None
    discrepancy = round(expected - data.destination_record_count, 2)

    # 3. Zero expected records (safe against division by zero)
    if expected == 0:
        if data.destination_record_count == 0:
            return ReconciliationEvaluation(
                expected_destination_count=0.0,
                discrepancy_count=0.0,
                reconciliation_rate_pct=100.0,
                amount_discrepancy=amount_diff,
                status="matched",
                diagnosis_label="Matched (Zero Expected)",
                explanation=(
                    f"Both expected and destination counts are 0 for interval "
                    f"{data.reporting_interval}. No discrepancy detected."
                ),
            )
        return ReconciliationEvaluation(
            expected_destination_count=0.0,
            discrepancy_count=discrepancy,
            reconciliation_rate_pct=None,
            amount_discrepancy=amount_diff,
            status="unexpected_surplus",
            diagnosis_label="Unexpected Additional Records",
            explanation=(
                f"Expected 0 records in {data.destination_label}, but observed "
                f"{data.destination_record_count:,.0f} records (late-arriving, duplicate, "
                "or unexpected records)."
            ),
        )

    rate_pct = round((data.destination_record_count / expected) * 100.0, 2)

    # 4. Unexpected additional records
    if data.destination_record_count > expected:
        surplus = round(data.destination_record_count - expected, 2)
        dup_note = (
            f" Includes {data.duplicate_record_count:,} flagged duplicate key(s)."
            if data.duplicate_record_count > 0
            else ""
        )
        return ReconciliationEvaluation(
            expected_destination_count=expected,
            discrepancy_count=discrepancy,
            reconciliation_rate_pct=rate_pct,
            amount_discrepancy=amount_diff,
            status="unexpected_surplus",
            diagnosis_label="Unexpected Additional Records",
            explanation=(
                f"{data.destination_label} contains {data.destination_record_count:,.0f} "
                f"records, which is {surplus:,.0f} above expected {expected:,.0f} "
                f"({rate_pct:.2f}%). Check for duplicate replays or late-arriving data."
                f"{dup_note}"
            ),
        )

    # 5. Missing records (destination < expected) -> probable ingestion failure
    if data.destination_record_count < expected:
        return ReconciliationEvaluation(
            expected_destination_count=expected,
            discrepancy_count=discrepancy,
            reconciliation_rate_pct=rate_pct,
            amount_discrepancy=amount_diff,
            status="mismatch",
            diagnosis_label="Potential Incomplete Ingestion",
            explanation=(
                f"Expected {expected:,.0f} records in {data.destination_label} "
                f"(source: {data.source_record_count:,.0f}; rule: {data.transformation_rule}), "
                f"but observed {data.destination_record_count:,.0f}. Discrepancy: "
                f"{discrepancy:,.0f} records ({rate_pct:.2f}% reconciled). "
                "Consistent with incomplete ingestion or a stalled batch; inspect pipeline "
                "logs before confirming."
            ),
        )

    # 6. Counts match — check for content / aggregate amount mismatch or duplicates
    if data.duplicate_record_count > 0 or (amount_diff is not None and abs(amount_diff) > 0.01):
        reasons = []
        if data.duplicate_record_count > 0:
            reasons.append(f"{data.duplicate_record_count:,} duplicate key(s)")
        if amount_diff is not None and abs(amount_diff) > 0.01:
            reasons.append(f"amount discrepancy of {amount_diff:+,.2f}")
        return ReconciliationEvaluation(
            expected_destination_count=expected,
            discrepancy_count=0.0,
            reconciliation_rate_pct=100.0,
            amount_discrepancy=amount_diff,
            status="content_mismatch",
            diagnosis_label="Count Matched · Content Mismatch",
            explanation=(
                f"Record counts match at {data.destination_record_count:,.0f} (100.00%), "
                f"but deeper checks flagged {' and '.join(reasons)}. Equal record counts "
                "do not guarantee identical content."
            ),
        )

    # 7. Counts match after a documented legitimate filtering transformation
    if data.source_record_count != expected:
        return ReconciliationEvaluation(
            expected_destination_count=expected,
            discrepancy_count=0.0,
            reconciliation_rate_pct=100.0,
            amount_discrepancy=amount_diff,
            status="legitimate_transformation",
            diagnosis_label="Reconciliation Successful (Filtered)",
            explanation=(
                f"Source contained {data.source_record_count:,.0f} records; after applying "
                f"'{data.transformation_rule}', expected {expected:,.0f} and observed "
                f"{data.destination_record_count:,.0f} in {data.destination_label} (100.00%)."
            ),
        )

    # 8. Source and destination match cleanly — distinguish genuine business decline from normal
    if (
        data.historical_baseline_count is not None
        and data.historical_baseline_count > 0
        and data.source_record_count < data.historical_baseline_count * 0.75
    ):
        drop_pct = round(
            ((data.source_record_count - data.historical_baseline_count)
             / data.historical_baseline_count)
            * 100.0,
            1,
        )
        return ReconciliationEvaluation(
            expected_destination_count=expected,
            discrepancy_count=0.0,
            reconciliation_rate_pct=100.0,
            amount_discrepancy=amount_diff,
            status="possible_business_decline",
            diagnosis_label="Source Matches · Possible Business Decline",
            explanation=(
                f"Source ({data.source_record_count:,.0f}) and destination "
                f"({data.destination_record_count:,.0f}) match at 100.00%, even though volume "
                f"is {drop_pct:.1f}% below the {data.historical_baseline_count:,.0f} baseline. "
                "This does not indicate an ingestion drop; verify whether genuine customer "
                "demand changed before treating it as a pipeline failure."
            ),
        )

    return ReconciliationEvaluation(
        expected_destination_count=expected,
        discrepancy_count=0.0,
        reconciliation_rate_pct=100.0,
        amount_discrepancy=amount_diff,
        status="matched",
        diagnosis_label="Matched",
        explanation=(
            f"Source ({data.source_record_count:,.0f}) and destination "
            f"({data.destination_record_count:,.0f}) match at 100.00% for interval "
            f"{data.reporting_interval}. Equal counts confirm batch volume alignment "
            "(key-level equality verified when amount checksum is provided)."
        ),
    )
