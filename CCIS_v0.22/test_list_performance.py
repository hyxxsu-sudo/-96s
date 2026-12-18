import app,tempfile,pathlib,time
with tempfile.TemporaryDirectory() as t:
 app.DB=pathlib.Path(t)/'test.db';app.init();app.put('config',app.DEFAULT);app.put('dataset',app.generate());d=app.data();day=d['as_of']
 start=time.perf_counter();old=[{**{k:v for k,v in f.items() if k not in ('financials','loans','consent_history')},**app.rating(f,day),**app.insurance_inputs.source_fields(f,day)} for f in d['companies'] if not f['deleted'] and f.get('created','')<=day];a=time.perf_counter()-start
 start=time.perf_counter();new=app.companies(day);b=time.perf_counter()-start
 assert old==new
 print(f'PASS: identical {len(new)} rows; old {a:.3f}s, new {b:.3f}s (single local run)')
