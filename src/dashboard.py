import json

def build_dashboard(df,summary,root):
    cols=['employee_id','period','department','region','currency','expected_net','net_pay','paid','payment_variance','exception','priority','anomaly_score']
    rows=json.loads(df[cols].to_json(orient='records'))
    template=(root/'src/dashboard_template.html').read_text()
    (root/'docs/index.html').write_text(template.replace('__DATA__',json.dumps(rows,separators=(',',':'))).replace('__METRICS__',json.dumps(summary)))
