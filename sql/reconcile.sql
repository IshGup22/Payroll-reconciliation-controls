WITH t AS (
 SELECT employee_id, period, COUNT(*) AS timesheet_rows,
 SUM(regular_hours) AS regular_hours, SUM(overtime_hours) AS overtime_hours
 FROM timekeeping GROUP BY employee_id, period
), p AS (
 SELECT employee_id, period, COUNT(*) AS payroll_rows,
 SUM(gross_pay) AS gross_pay, SUM(deductions) AS deductions, SUM(net_pay) AS net_pay
 FROM payroll GROUP BY employee_id, period
), b AS (
 SELECT employee_id, period, COUNT(*) AS payment_rows, SUM(amount) AS paid
 FROM payments GROUP BY employee_id, period
), base AS (
 SELECT s.employee_id,s.period,e.department,e.region,e.currency,e.hourly_rate,e.deduction_rate,
 COALESCE(t.timesheet_rows,0) AS timesheet_rows, COALESCE(p.payroll_rows,0) AS payroll_rows,
 COALESCE(b.payment_rows,0) AS payment_rows,t.regular_hours,t.overtime_hours,
 ROUND((t.regular_hours+1.5*t.overtime_hours)*e.hourly_rate,2) AS expected_gross,
 p.gross_pay,p.deductions,p.net_pay,b.paid
 FROM schedule s JOIN employees e USING(employee_id)
 LEFT JOIN t USING(employee_id,period) LEFT JOIN p USING(employee_id,period) LEFT JOIN b USING(employee_id,period)
), calc AS (
 SELECT *,ROUND(expected_gross*deduction_rate,2) AS expected_deductions,
 ROUND(paid-net_pay,2) AS payment_variance FROM base
)
SELECT *, ROUND(expected_gross-expected_deductions,2) AS expected_net,
 ROUND(gross_pay-expected_gross,2) AS gross_variance,
 ROUND(deductions-expected_deductions,2) AS deduction_variance,
 CASE WHEN timesheet_rows=0 THEN 'Missing timekeeping'
 WHEN payroll_rows=0 THEN 'Missing payroll'
 WHEN payroll_rows>1 THEN 'Duplicate payroll'
 WHEN payment_rows=0 THEN 'Missing payment'
 WHEN payment_rows>1 THEN 'Duplicate payment'
 WHEN ABS(gross_pay-expected_gross)>0.02 THEN 'Gross pay variance'
 WHEN ABS(deductions-expected_deductions)>0.02 THEN 'Deduction variance'
 WHEN ABS(net_pay-(gross_pay-deductions))>0.02 THEN 'Net pay variance'
 WHEN ABS(payment_variance)>0.02 THEN 'Payment variance'
 ELSE 'Clear' END AS exception
FROM calc ORDER BY period, employee_id;
