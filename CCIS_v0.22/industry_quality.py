"""Read-only current-data KSIC coverage; never infer real business activity."""
import ksic

def audit(dataset):
    rows=[]
    for f in dataset['companies']:
        if f.get('deleted'): continue
        try:
            ksic.validate(f, required=True)
            status='synthetic' if f['ksic_origin']=='synthetic' else 'user_entered'
        except (ValueError, KeyError, TypeError):
            status='invalid' if f.get('ksic_code') else 'missing'
        rows.append(dict(id=f['id'],name=f['name'],industry=f['industry'],section=f.get('ksic'),code=f.get('ksic_code'),status=status))
    counts={s:sum(r['status']==s for r in rows) for s in ('synthetic','user_entered','invalid','missing')}
    return dict(total=len(rows),counts=counts,catalog_complete=True,verified_business_activity=0,rows=rows)
