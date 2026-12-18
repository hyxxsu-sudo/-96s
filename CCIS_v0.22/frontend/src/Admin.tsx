import React,{useState} from 'react';
import {api,downloadJson,Load,Row,Table,useAction,useData} from './shared';
import {Rating} from './Company';

export function Quality(){
 const d=useData('quality',()=>api('ksic/quality')),[filter,set]=useState('');
 if(!d.value)return <Load error={d.error}/>;
 const names:Record<string,string>={synthetic:'가상 부여',user_entered:'사용자 입력 (미검증)',missing:'미확보',invalid:'불일치'};
 return <><h1>업종 데이터 품질</h1><p>제11차 공식 분류표 1,205개 세세분류 · 현재 활성 기업 {d.value.total}개 · 실제 주사업 증빙 확인 {d.value.verified_business_activity}개</p><label>부여 상태 <select value={filter} onChange={e=>set(e.target.value)}><option value="">전체</option>{Object.entries(names).map(([k,v])=><option key={k} value={k}>{v} ({d.value!.counts[k]})</option>)}</select></label><Table rows={d.value.rows.filter((r:Row)=>!filter||r.status===filter).map((r:Row)=>({id:r.id,name:r.name,industry:r.industry,대분류:r.section,세세분류:r.code,상태:names[r.status]}))}/></>
}
export function Dart({day}:{day:string}){
 const d=useData(day,()=>api<Row[]>('references/dart?as_of='+day));if(!d.value)return <Load error={d.error}/>;
 return <><h1>DART 공시 참고자료</h1>{d.value.length?d.value.map(r=><section key={r.receipt}><h2>{r.issuer} · {r.basis}</h2><p>접수일 {r.published} · <a href={r.source} target="_blank" rel="noreferrer">사업보고서 {r.receipt}</a></p><p>단위 원 · 과거 연도 열은 이 제출본의 비교 수치입니다. 가상기업의 등급 산정에서 제외됩니다.</p><Table rows={r.observations}/></section>):<p>기준일까지 입수한 공시 표본이 없습니다.</p>}</>
}
export function History(){
 const d=useData('history',()=>api<Row[]>('history')),[query,set]=useState(''),[snap,select]=useState<Row>(),action=useAction();
 if(!d.value)return <Load error={d.error}/>;
 const rows=d.value.filter(r=>[r.company_id,r.as_of,r.change_reason,r.display_rating].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
 return <><h1>평가 이력</h1><label>기업 ID·사유·등급·기준일 검색 <input value={query} onChange={e=>{set(e.target.value);select(undefined)}}/></label><Table paged pageKey={query} countLabel="검색 결과" rows={rows.map(r=>({이력:r.history_id,company_id:r.company_id,display_rating:r.display_rating,as_of:r.as_of,version:r.version,change_reason:r.change_reason,evaluated_at:r.evaluated_at,재현:<button disabled={!r.snapshot_available||action.busy} onClick={()=>action.run(async()=>select(await api('history/'+r.history_id+'/snapshot')))}>재현 #{r.history_id}</button>}))}/>{action.feedback}
 {snap&&<section className="card"><h2>이력 #{snap.history_id} 재현</h2><p>보존 엔진 {snap.engine_id??'미확인'} · {snap.matches_archived_engine==null?'검증 불가':snap.matches_archived_engine?'일치':'불일치'} · 현행 엔진 {snap.matches_current_engine?'일치':'불일치'}</p><Rating r={snap.original}/><details><summary>저장 입력과 재현 결과 JSON</summary><pre>{JSON.stringify(snap,null,2)}</pre></details></section>}</>
}
export function Observations(){
 const [before,setBefore]=useState<number[]>([]),[id,setId]=useState(''),[cid,setCid]=useState('C001'),[result,set]=useState<Row>(),a=useAction();
 const d=useData(before.join(','),()=>api<Row[]>('observations'+(before.length?'?before='+before.at(-1):'')));
 if(!d.value)return <Load error={d.error}/>;
 const current=d.value.find(r=>String(r.id)===id)??d.value[0];
 return <><h1>관측 시점 복원</h1><p>저장 시각에 시스템이 보유했던 기업·부실 상태와 모형 설정으로 평가합니다. 복원 가능한 최초 시점은 이 버전에서 만든 첫 기록입니다.</p>
 <label>관측 기록 <select value={current?.id??''} onChange={e=>{setId(e.target.value);set(undefined)}}>{d.value.map(r=><option key={r.id} value={r.id}>#{r.id} · {r.recorded_at}</option>)}</select></label> <button disabled={!before.length} onClick={()=>{setBefore(before.slice(0,-1));set(undefined)}}>최근 기록</button><button disabled={d.value.length<100} onClick={()=>{setBefore([...before,d.value!.at(-1)!.id]);set(undefined)}}>이전 기록</button>
 <form onSubmit={e=>{e.preventDefault();set(undefined);a.run(async()=>set(await api('observations/'+current.id+'/companies/'+encodeURIComponent(cid.trim()))))}}><label>기업 ID <input required value={cid} onChange={e=>{setCid(e.target.value);set(undefined)}}/></label> <button disabled={!current||a.busy}>복원</button></form>{a.feedback}
 {result&&<><h2>{result.company.name} · #{result.observation_id}</h2><p>관측 {result.recorded_at} · 데이터 기준일 {result.dataset_as_of} · 엔진 {result.engine_id}</p><Rating r={result.rating}/><details><summary>관측 당시 입력값</summary><pre>{JSON.stringify({company:result.company,config:result.config},null,2)}</pre></details></>}</>
}
export function Transfer({changed}:{changed:()=>Promise<void>}){
 const [file,setFile]=useState<File|null>(null),[preview,setPreview]=useState<Row>(),a=useAction();
 return <><h1>JSON 가져오기·내보내기</h1><button disabled={a.busy} onClick={()=>a.run(async()=>{const d=await api('export');downloadJson('CCIS_'+d.as_of+'.json',d)})}>JSON 내보내기</button>
 <h2>데이터 가져오기</h2><p>검증 후 적용하면 현재 데이터셋을 백업하고 교체합니다. 저장한 평가 이력은 계속 조회할 수 있습니다.</p><input type="file" accept=".json,application/json" disabled={a.busy} onChange={e=>{setFile(e.target.files?.[0]??null);setPreview(undefined)}}/> <button disabled={!file||a.busy} onClick={()=>a.run(async()=>{setPreview(undefined);setPreview(await api('import?preview=true','POST',JSON.parse(await file!.text())))})}>검증</button>
 {preview&&<div className="card"><p>기업 {preview.companies}개 · 거래 {preview.links}건 · 매출 {preview.sales}건</p><button disabled={a.busy} onClick={()=>{if(confirm('검증한 데이터셋을 적용할까요?'))a.run(async()=>{await api('import?preview=false','POST',JSON.parse(await file!.text()));setPreview(undefined);await changed()},'가져오기를 완료했습니다.')}}>검증한 파일 적용</button></div>}{a.feedback}</>
}
export function Settings({day,changed,exit}:{day:string,changed:()=>Promise<void>,exit:()=>void}){
 const [n,reload]=useState(0),d=useData(String(n),()=>api('config')),[seed,setSeed]=useState('42'),[method,choose]=useState('legacy'),[old,setOld]=useState(''),[password,setPassword]=useState(''),a=useAction();
 return <><h1>시스템 설정</h1>{d.value?<Config key={d.value.version} cfg={d.value} saved={()=>reload(n+1)}/>:<Load error={d.error}/>}
 <h2>관리자 비밀번호 변경</h2><form onSubmit={e=>{e.preventDefault();a.run(async()=>{await api('password','POST',{old,new:password});exit()})}}><input required type="password" aria-label="현재 비밀번호" placeholder="현재 비밀번호" value={old} onChange={e=>setOld(e.target.value)}/> <input required minLength={12} maxLength={128} type="password" aria-label="새 비밀번호" placeholder="새 비밀번호 (12자 이상)" value={password} onChange={e=>setPassword(e.target.value)}/> <button disabled={a.busy}>비밀번호 변경</button></form>
 <h2>가상 데이터 재생성</h2><label>생성 방식 <select value={method} onChange={e=>choose(e.target.value)}><option value="legacy">기존 시드 방식</option><option value="bok2024_margin">한국은행 2024 업종 분위수 적용</option></select></label>{method==='bok2024_margin'&&<p>비교 가능한 법인의 2025년 영업이익률을 전년도 업종 사분위 범위에서 합성합니다.</p>} <label>시드 <input type="number" value={seed} onChange={e=>setSeed(e.target.value)}/></label> <button disabled={a.busy||!seed} onClick={()=>{if(confirm(day+' 기준으로 백업 후 재생성할까요?'))a.run(async()=>{await api('regenerate','POST',{seed:Number(seed),as_of:day,method});await changed()},'재생성했습니다.')}}>재생성</button>{a.feedback}</>
}
function Config({cfg,saved}:{cfg:Row,saved:()=>void}){
 const [fields,update]=useState<Record<string,string>>(()=>Object.fromEntries(Object.entries(cfg).filter(([,v])=>Array.isArray(v)).map(([k,v])=>[k,v.join(', ')]))),a=useAction();
 const labels:Record<string,string>={cuts:'1~10등급 하한 점수',TV:'TV 등급별 PD (%)',NTV:'NTV 등급별 PD (%)',weights_tv:'TV 재무·여신·기본 가중치',weights_ntv:'NTV 여신·기본 가중치'};
 return <form onSubmit={e=>{e.preventDefault();a.run(async()=>{const payload=Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.split(',').map(x=>x.trim()===''?null:Number(x.trim()))]));await api('config','POST',{...payload,version:cfg.version});saved()})}}><h2>평가모형 · 버전 {cfg.version}</h2><div className="formgrid">{Object.entries(fields).map(([k,v])=><label key={k}>{labels[k]??k}<input required value={v} onChange={e=>update({...fields,[k]:e.target.value})}/></label>)}</div><button className="primary" disabled={a.busy}>모형 저장</button>{a.feedback}</form>
}
