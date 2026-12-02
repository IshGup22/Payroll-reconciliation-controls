"""Generate synthetic payroll extracts and reconcile scheduled employee-periods."""
from pathlib import Path
import csv, sqlite3, json, random, calendar, time
from decimal import Decimal, ROUND_HALF_UP
from collections import Counter
import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'; OUT=ROOT/'outputs'
def money(x): return float(Decimal(str(x)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))
def generate(seed=42):
    r=random.Random(seed); employees=[]; schedule=[]; timekeeping=[]; payroll=[]; payments=[]; truth=[]
    regions=['ON','BC','AB','NY','TX']; departments=['Operations','Finance','Customer Service','Technology','People']
    periods=[f'2026-{m:02d}-{d:02d}' for m in range(1,7) for d in (15,calendar.monthrange(2026,m)[1])]
    for i in range(360):
        region=r.choice(regions); emp=f'E{i+1:04d}'; rate=r.randint(24,55); deduction=r.choice([.18,.22,.25,.28]); currency='CAD' if region in regions[:3] else 'USD'
        employees.append([emp,r.choice(departments),region,currency,rate,deduction])
        for period in periods:
            schedule.append([emp,period]); hours=r.randint(72,88); ot=r.choice([0,0,0,2,4,6]); gross=money((hours+1.5*ot)*rate); ded=money(gross*deduction); net=money(gross-ded)
            issue=r.choices(['Clear','Missing timekeeping','Missing payroll','Duplicate payroll','Missing payment','Duplicate payment','Gross pay variance','Deduction variance','Net pay variance','Payment variance'],[90,1,0.5,0.7,0.8,0.5,2,1.5,1,2])[0]
            truth.append([emp,period,issue]); pay=net
            if issue=='Gross pay variance': gross+=r.choice([-1,1])*rate*2; ded=money(gross*deduction); net=money(gross-ded); pay=net
            if issue=='Deduction variance': ded+=25; net=money(gross-ded); pay=net
            if issue=='Net pay variance': net+=50; pay=net
            if issue=='Payment variance': pay+=r.choice([-75,100])
            if issue!='Missing timekeeping': timekeeping.append([emp,period,hours,ot])
            if issue!='Missing payroll': payroll.append([emp,period,money(gross),money(ded),money(net)])
            if issue=='Duplicate payroll': payroll.append(payroll[-1].copy())
            if issue!='Missing payment': payments.append([emp,period,money(pay)])
            if issue=='Duplicate payment': payments.append(payments[-1].copy())
    tables={'employees':(['employee_id','department','region','currency','hourly_rate','deduction_rate'],employees),'schedule':(['employee_id','period'],schedule),'timekeeping':(['employee_id','period','regular_hours','overtime_hours'],timekeeping),'payroll':(['employee_id','period','gross_pay','deductions','net_pay'],payroll),'payments':(['employee_id','period','amount'],payments),'injected_truth':(['employee_id','period','injected_issue'],truth)}
    for name,(cols,rows) in tables.items(): pd.DataFrame(rows,columns=cols).to_csv(DATA/f'{name}.csv',index=False)
def reconcile():
    with sqlite3.connect(':memory:') as conn:
        for table in ['employees','schedule','timekeeping','payroll','payments']:
            pd.read_csv(DATA/f'{table}.csv').to_sql(table,conn,index=False)
        df=pd.read_sql_query((ROOT/'sql/reconcile.sql').read_text(),conn)
    df['status']=np.where(df.exception.eq('Clear'),'Clear','Review')
    df['priority']=np.select([df.exception.isin(['Missing payroll','Duplicate payroll','Missing payment','Duplicate payment']),df.status.eq('Review')],['High','Standard'],default='None')
    return df

def main():
    generate(); start=time.perf_counter(); df=reconcile(); elapsed=time.perf_counter()-start
    truth=pd.read_csv(DATA/'injected_truth.csv'); check=df.merge(truth,on=['employee_id','period'],validate='one_to_one'); assert len(check)==len(truth)
    # Experimental unsupervised ranking, trained on earlier cycles only. Controls remain authoritative.
    features=pd.DataFrame({'gross_gap':df.gross_variance.abs().fillna(0),'deduction_gap':df.deduction_variance.abs().fillna(0),'payment_gap':df.payment_variance.abs().fillna(0),'net_gap':(df.net_pay-df.gross_pay+df.deductions).abs().fillna(0),'timesheet_rows':df.timesheet_rows,'payroll_rows':df.payroll_rows,'payment_rows':df.payment_rows})
    train=df.period<'2026-05-01'; model=IsolationForest(n_estimators=150,random_state=42,contamination='auto').fit(features[train]); df['anomaly_score']=(-model.score_samples(features)).round(5)
    hold=df.loc[~train].copy(); budget=int(np.ceil(len(hold)*.10)); selected=hold.nlargest(budget,'anomaly_score'); recall=float(selected.status.eq('Review').sum()/hold.status.eq('Review').sum())
    df.to_csv(OUT/'reconciliation.csv',index=False); df[df.status=='Review'].to_csv(OUT/'exceptions.csv',index=False)
    cycle=df.assign(flagged=df.status.eq('Review').astype(int),high=df.priority.eq('High').astype(int)).groupby('period').agg(records=('employee_id','size'),exceptions=('flagged','sum'),high_priority=('high','sum')).reset_index()
    cycle['exception_rate']=cycle.exceptions/cycle.records; cycle.to_csv(OUT/'cycle_summary.csv',index=False)
    summary={'records':len(df),'employees':df.employee_id.nunique(),'cycles':df.period.nunique(),'exceptions':int(df.status.eq('Review').sum()),'high_priority':int(df.priority.eq('High').sum()),'rule_accuracy':float(check.exception.eq(check.injected_issue).mean()),'holdout_records':len(hold),'holdout_exceptions':int(hold.status.eq('Review').sum()),'ml_review_budget':budget,'ml_recall_at_budget':recall,'runtime_seconds':round(elapsed,3),'manual_minutes_per_record':2,'review_minutes_per_exception':5}
    summary['manual_hours']=round(len(df)*2/60,2); summary['exception_review_hours']=round(summary['exceptions']*5/60,2); summary['modeled_hours_reduction_pct']=round(100*(1-summary['exception_review_hours']/summary['manual_hours']),2)
    (OUT/'metrics.json').write_text(json.dumps(summary,indent=2)); print(json.dumps(summary,indent=2))
    from dashboard import build_dashboard
    build_dashboard(df,summary,ROOT)
if __name__=='__main__': main()
