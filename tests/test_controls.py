import sys
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from run import reconcile

def test_population_and_unique_grain():
    df=reconcile(); schedule=pd.read_csv(ROOT/'data/schedule.csv')
    assert len(df)==len(schedule)==4320
    assert not df.duplicated(['employee_id','period']).any()

def test_injected_exceptions():
    df=reconcile(); truth=pd.read_csv(ROOT/'data/injected_truth.csv')
    merged=df.merge(truth,on=['employee_id','period'],validate='one_to_one')
    assert len(merged)==len(truth)
    assert (merged.exception==merged.injected_issue).all()
    assert merged.exception.nunique()==10

def test_clear_records_balance():
    df=reconcile(); clean=df[df.status=='Clear']
    assert clean.payment_variance.abs().max()<=.02
    assert clean.gross_variance.abs().max()<=.02
    assert clean.deduction_variance.abs().max()<=.02
    assert (clean.payment_rows==1).all()

def test_currency_mapping_and_priority():
    df=reconcile()
    assert (df.loc[df.region.isin(['ON','BC','AB']),'currency']=='CAD').all()
    assert (df.loc[df.region.isin(['NY','TX']),'currency']=='USD').all()
    assert df.loc[df.exception.isin(['Missing payroll','Duplicate payroll','Missing payment','Duplicate payment']),'priority'].eq('High').all()

def test_duplicate_records_are_not_multiplied():
    df=reconcile(); dup=df[df.exception=='Duplicate payroll']
    assert len(dup)>0 and dup.payroll_rows.eq(2).all() and dup.payment_rows.eq(1).all()
