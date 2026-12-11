# Payroll Reconciliation & Payment Controls

A reconciliation workflow for semi-monthly payroll, built around the checks that need to happen before and after payments are released. The goal is to replace a full manual review with a structured exception queue while keeping the underlying calculations traceable.

## Results

| Measure | Result |
| --- | ---: |
| Scheduled employee-period records | 4,320 |
| Employees | 360 |
| Pay cycles | 12 |
| Records requiring review | 426 (9.86%) |
| High-priority exceptions | 111 |
| Agreement with injected test cases | 100% |
| Modeled manual review effort | 144 hours |
| Modeled exception-only review effort | 35.5 hours |
| Modeled reduction in review effort | 75.35% |

These results come from a reproducible synthetic dataset. Review-hour estimates assume two minutes per scheduled record under a manual review and five minutes per flagged record under an exception-based approach. They exclude setup, clean-record sampling, remediation and sign-off. They are not measured staff time savings.

## Dashboard

Open [`docs/index.html`](https://ishgup22.github.io/Payroll-reconciliation-controls/) in a browser. The dashboard is self-contained and works offline. It includes filters for period, region, department and priority, an exception trend, a control breakdown, separate CAD/USD payment totals, and an exportable review queue.

For GitHub Pages, publish the `docs` folder from the main branch. No backend or API key is needed.

## Approach

```mermaid
flowchart LR
    A[Employee master] --> E[SQL reconciliation]
    B[Pay schedule and timekeeping] --> E
    C[Payroll register] --> E
    D[Payment extract] --> E
    E --> F[Exception queue]
    E --> G[Isolation Forest ranking]
    F --> H[Dashboard and review workbook]
    G --> H
```

The pay schedule defines the expected employee-period population. Source files are aggregated at that grain before joining, preventing duplicate payroll and payment rows from multiplying one another. SQL calculates expected gross pay, deductions and net pay, then checks recorded values against those calculations.

The data covers Ontario, British Columbia, Alberta, New York and Texas. CAD and USD amounts are reported separately. Hourly rates, overtime multipliers and deduction rates are illustrative assumptions; the project does not implement provincial, state or federal payroll tax rules.

### Control rules

| Control | Condition | Review action |
| --- | --- | --- |
| Missing timekeeping | No timesheet for a scheduled record | Confirm approved hours |
| Missing payroll | No payroll register entry | Check payroll inclusion |
| Duplicate payroll | Multiple register rows | Verify duplicate or adjustment |
| Missing payment | No payment record | Check release or rejection status |
| Duplicate payment | Multiple payment rows | Investigate possible overpayment |
| Gross pay variance | Gross differs from expected by more than $0.02 | Check hours and rates |
| Deduction variance | Deductions differ from expected by more than $0.02 | Review deduction inputs |
| Net pay variance | Net differs from gross less deductions | Recheck calculations |
| Payment variance | Payment differs from register net pay | Reconcile payment extract |

Missing or duplicate payroll/payment records receive high priority. A single primary exception is selected in the order above. The generated dataset contains at most one injected issue per employee-period. The injected labels are used for evaluation, not as inputs to the control query.

### Experimental anomaly ranking

An Isolation Forest model ranks unusual records using reconciliation gaps and source row counts. January–April cycles are used for training and May–June for holdout evaluation. In the holdout, reviewing the 144 highest-scored records (10% of 1,440) captures 140 of 140 flagged cases. This is an intentionally simplified test: injected anomalies are distinctive, and the model uses features already related to the control rules. It does not establish production performance or replace deterministic checks. The dashboard sorts by control priority first, then anomaly score.

## Repository layout

```
data/                     Synthetic source extracts and injected test labels
sql/reconcile.sql         Reconciliation and exception rules
src/run.py                Data generation, SQL execution and model evaluation
src/dashboard.py          Dashboard builder
src/dashboard_template.html  Interactive dashboard template
outputs/reconciliation.csv  Complete reconciled dataset
outputs/exceptions.csv      Exception-only review queue
outputs/metrics.json        Run metrics and assumptions
outputs/payroll_review.xlsx  Excel review workbook
outputs/cycle_summary.csv   Cycle-level control totals
docs/index.html           Standalone dashboard
tests/test_controls.py    Reconciliation checks
```

## Run locally

Python 3.10 or later is recommended.

```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
python src/run.py
python -m pytest -q
```

The pipeline regenerates the synthetic CSV extracts, reconciled outputs, metrics and dashboard. The included Excel workbook is a review snapshot of the bundled run; its formulas update when review statuses change. Runtime varies by machine.

## Limitations and next steps

- The synthetic population does not contain real employee or banking information.
- Source rows outside the scheduled population, multiple simultaneous exceptions, duplicate timesheets, retroactive adjustments, leave and statutory tax calculations are outside the current test scope.
- Payment totals are recorded amounts, not approved disbursements. Differences require investigation and sign-off.
- A production version would add source completeness checks, role-based access, masked identifiers, independent approval and documented payroll rules for each jurisdiction.
