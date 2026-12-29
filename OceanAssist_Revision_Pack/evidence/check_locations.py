"""Offline audit for the December 2026 submission. Run with Python and pandas.
The test doubles replace HTTP and Gemini. No credential or internet access is used.
Production source files are unchanged. Existing logs are read, never overwritten.
"""
import csv, json, hashlib, sys, types, os, tempfile, runpy, collections, contextlib
from datetime import datetime, timezone
from unittest.mock import patch
from pathlib import Path
import pandas as pd

ROOT=Path(__file__).resolve().parent
REV=ROOT/'revised'
FIX=REV/'fixtures'
POINTS={'P01':('Chennai',13.08,80.45),'P02':('Puducherry',11.94,80.0),
        'P03':('Nagapattinam',10.77,80.05)}
records=json.loads((FIX/'cases.json').read_text(encoding='utf8'))
saved={r['id']:r for r in map(json.loads,next(ROOT.glob('replay_*.jsonl')).read_text(encoding='utf8').splitlines())}
assert len(records)==len(saved)==len(set(r['test_id'] for r in records))==25
def readrows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return [r for r in csv.reader(f) if r and r[0]!='Test ID']
def load_data(case):
    return pd.read_csv(FIX/'forecasts'/case['forecast'])
def canonical(df):
    return df.to_csv(index=False,lineterminator='\n')
def digest(df):
    return hashlib.sha256(canonical(df).encode()).hexdigest()
def clean(s):return s.replace('\r\n','\n').strip()
def output(path,rows):
    with (ROOT/path).open('w',encoding='utf-8-sig',newline='') as out:
        w=csv.DictWriter(out,list(rows[0]))
        w.writeheader()
        w.writerows(rows)
sys.path.insert(0,str(REV))
from evaluate import replay
from forecast_stats import validate,resolve
from main import DISCLAIMER
from test_stage3 import EXPECTED
# Check all 25 outputs against the saved JSONL and expected kinds and facts.
offline={r['id']:r for r in replay()}
for k,record in offline.items():
    kind,*facts=EXPECTED[k]
    assert record['kind']==kind and all(s in record['answer'] for s in facts),k
    assert record['answer'].endswith(DISCLAIMER) and record['answer'].count(DISCLAIMER)==1
    assert saved[k]['answer']==record['answer'],k
    for field in ('test_id','timestamp','lat','lon','forecast','question','location'):
        assert saved[k][field]==record[field],(k,field)
print('25/25 revised answers agree with the saved run and expected facts.')
print('Saved routes',dict(collections.Counter(r['mode'] for r in saved.values())))
with (ROOT/'Stage2.csv').open(encoding='utf-8-sig') as f:
    scored={r['Case']:r for r in csv.DictReader(f)}
assert len(scored)==15
# Link each of the 15 raw log rows to a case, then to its own archived file.
points={}
participants=[]
for i,(group,(city,lat,lon)) in enumerate(POINTS.items(),1):
    raw=readrows(ROOT/'session_logs'/f'test_results_user{i}.csv')
    assert len(raw)==5
    for j,row in enumerate(raw,1):
        k=f'{group}-{j:02d}'
        rec=offline[k]
        assert row[0]==rec['test_id']==scored[k]['Test ID']
        assert row[1].strip()==rec['question'].strip() and clean(row[2])==clean(rec['baseline']),k
        assert Path(row[3].replace('\\','/')).name==rec['forecast']==scored[k]['Forecast file']
        assert row[7]==rec['location']
        assert (float(row[8]),float(row[9]))==(lat,lon)==(rec['lat'],rec['lon'])
        assert (float(scored[k]['Latitude']),float(scored[k]['Longitude']))==(lat,lon)
        df=load_data(rec)
        assert not validate(df).isna().any().any()
        assert canonical(points.setdefault((lat,lon),df))==canonical(df)
        assert list(df.time)==list(next(iter(points.values())).time)
        participants.append(rec)
    print(city,lat,lon,'5/5 linked, normalized SHA-256 prefix',digest(df)[:12])
assert len(set(map(digest,points.values())))==3
assert len(set(digest(load_data(r)) for r in records))==5
# Test the actual outgoing parameter construction and data flow up to the answers.
# Capture outbound coordinates before choosing any stubbed data. Use copies of
# existing tables as responses, not today's weather. Neither SDK is contacted.
requests=types.ModuleType('requests')
calls=[]
def get(url,params,timeout):
    assert url=='https://marine-api.open-meteo.com/v1/marine'
    assert params['forecast_hours']==48 and params['timezone']=='Asia/Kolkata'
    assert params['hourly'].split(',')==list(next(iter(points.values())).columns[1:])
    coords=(params['latitude'],params['longitude'])
    calls.append(coords)
    return types.SimpleNamespace(raise_for_status=lambda:None,
             json=lambda:dict(hourly=points[coords].to_dict('list')))
requests.get=get
old_prompts=[]
def fake_generate_content(*,model,contents):
    old_prompts.append(contents)
    return types.SimpleNamespace(text='Mock output, not scored')
genai=types.ModuleType('google.genai')
genai.errors=types.SimpleNamespace()
genai.Client=lambda **kw:types.SimpleNamespace(models=types.SimpleNamespace(generate_content=fake_generate_content))
google=types.ModuleType('google')
google.genai=genai
mocks={'requests':requests,'google':google,'google.genai':genai,
       'dotenv':types.SimpleNamespace(load_dotenv=lambda:None)}
class Frozen(datetime):
    @classmethod
    def now(cls,tz=None):return when.astimezone(tz)
checks=[]
with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp), patch.dict(sys.modules,mocks), patch.dict(os.environ,{'GEMINI_API_KEY':''}):
    orig=ROOT/'original'
    with patch.dict(sys.modules,{'forecast_stats':types.SimpleNamespace(**runpy.run_path(str(orig/'forecast_stats.py'))),
                                 'marine_api':types.SimpleNamespace(**runpy.run_path(str(orig/'marine_api.py')))}):
        old=runpy.run_path(str(orig/'main.py'))['ask_agent']
    new=runpy.run_path(str(REV/'main.py'))['ask_agent']
    def echo(prompt):return prompt.split('\n',1)[-1]
    new.__globals__.update(datetime=Frozen,OUTPUT=Path(tmp)/'replay',generate=echo)
    for rec in participants:
        k=rec['id']; when=datetime.fromisoformat(rec['timestamp'])
        pair=(rec['lat'],rec['lon'])
        args=(rec['question'],rec['location'],*pair)
        calls.clear()
        old(*args)
        assert calls==[pair],(k,'original request',calls)
        assert canonical(points[pair]).strip() in clean(old_prompts[-1]),(k,'original prompt')
        calls.clear()
        text=new(*args)
        assert calls==[pair],(k,'revised request',calls)
        assert text==saved[k]['answer'],(k,'answer',text[:140])
        ans=resolve(args[0],args[1],points[pair],when)
        alt=resolve(args[0],args[1],points[(13.08,80.45)],when)
        contrast='Reference' if k.startswith('P01') else ('Changed' if ans.factual else 'Refusal unchanged')
        if k.startswith(('P02','P03')):
            assert (ans!=alt)==ans.factual,k
        checks.append({'Case':k,'Requested point':POINTS[k[:3]][0],'Original label':args[1],
          'Latitude N':pair[0],'Longitude E':pair[1],'Original HTTP parameters':'Pass',
          'Revised HTTP parameters':'Pass','Original prompt data':'Pass','Revised text vs saved':'Pass',
          'File':rec['forecast'],'Normalized CSV SHA-256':digest(points[pair]),
          'Question':args[0],'Before content':scored[k]['Original content'],'After content':'Pass',
          'Revised English answer':ans.en,'With Chennai substituted':alt.en,'Comparison':contrast})
assert sum(x['Comparison']=='Changed' for x in checks)==5
assert sum(x['Comparison']=='Refusal unchanged' for x in checks)==5
print('15/15 original and 15/15 revised coordinate requests matched (mock HTTP).')
print('For the 10 non-Chennai questions, replacing the data with Chennai changed')
print('all five numerical answers and left all five refusals unchanged.')
print('These CSVs do not preserve the returned API grid coordinates.')
output('Location_checks.csv',checks)
