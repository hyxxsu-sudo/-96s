import {ProfileInputs,Designer,DesignEvidence} from './DesignProfile';
import {BuyerInputs,sourceCells,identifier,identityLabel} from './Insurance';
import {Sales} from './Sales';
import {trendRows} from './trends';
import React,{useState} from 'react';
import {api,Cards,downloadJson,fmt,label,Load,percent,Row,Table,useAction,useData} from './shared';

export function Rating({r}:{r:Row}){
 const financial:Row[]=r.score_details.financial??[],credit:Row=r.score_details.credit??{};
 return <><p>기준일 {r.as_of} · 모형 {r.version} · 1년 PD는 가상값입니다.</p><Cards items={[[r.display_rating,fmt(r.score)],['1년 PD',percent(r.pd_1year)],['재무점수',fmt(r.financial_score)],['여신점수',fmt(r.credit_score)],['기본점수',fmt(r.basic_score)]]}/>
 <h3>위험 제한 사유</h3><p>{r.reasons.join(' · ')||'기록된 제한 사유 없음'}</p><h3>재무 항목별 평가</h3><p className="note">상대점수는 임시 환산표를 사용합니다.</p><Table rows={financial.map(x=>{const ratio=['receivables_turnover','asset_turnover','interest_coverage'].includes(x.metric);return {지표:label(x.metric),지표값:x.value==null?null:fmt(x.value*(ratio?1:100))+(ratio?'배':'%'),절대점수:x.absolute_score,'임시 상대점수':x.relative_proxy_score,배점:x.weight,획득점수:fmt(x.weight*(.6*x.absolute_score+.4*x.relative_proxy_score)/100)}})}/>
 <h3>여신 항목별 평가</h3><Table rows={Object.entries(credit).map(([k,v])=>({항목:label(k),환산점수:v}))}/></>
}

function Trends({f,mode,day}:{f:Row,mode:string,day:string}){
 const rows=trendRows(f,mode,day);if(!rows.length)return <p>추이 자료 없음</p>;
 return <section><h3>{mode==='financials'?'재무':'여신'} 추이 · 백만원</h3><div className="riskgrid">{Object.keys(rows[0]).filter(k=>k!=='period').map(key=>{const max=Math.max(1,...rows.map(x=>Math.abs(x[key]??0)));return <div className="card" key={key}><h3>{label(key)}</h3>{rows.map(x=><div className="trendrow" key={x.period}><span>{x.period}</span><div className="track signed">{x[key]!=null&&<i className="trendbar" style={{background:x[key]<0?'#f06464':'#1ed760',width:(50*Math.abs(x[key])/max)+'%',left:(x[key]<0?50-50*Math.abs(x[key])/max:50)+'%'}}/>}</div><span>{x[key]==null?'미확보':fmt(x[key]/1e6,1)}</span></div>)}</div>})}</div></section>
}
function Peers({rows,national,industry}:{rows:Row[],national:Row,industry:Row}){
 return <><h2>업종 실측 참고 비교</h2>{rows.length?rows.map(r=><section key={r.year}><h3>{r.year}년 · KSIC {r.section} · {r.kind==='quartiles'?'기업별 분위수':'업종 집계'}</h3><p>공표 {r.published} · 모든 지표 % · <a href={r.source} target="_blank" rel="noreferrer">한국은행 원표 PDF {r.pdf_page}쪽</a></p>
 <Table rows={r.metrics.map((m:Row)=>({지표:label(m.metric),기업:m.company,...(r.kind==='quartiles'?{'25%':m.q25,'중위수':m.q50,'75%':m.q75}:{업종집계:m.aggregate})}))}/></section>):<p>기준일에 비교할 수 있는 동일 업종·결산연도 자료가 없습니다.</p>}
 {[['전국 법인 집계',national],['2024년 제조업 집계',industry]].map(([name,data])=>{const d=data as Row;return <details key={String(name)}><summary>{String(name)}</summary>{d.status==='reference_only'?<><p>{d.year}년 · 공표 {d.published}</p><Table rows={d.metrics.map((x:Row)=>({지표:label(x.metric),기업:x.company==null?null:percent(x.company),집계:percent(x.reference),'차이(%p)':x.difference==null?null:fmt(x.difference*100)}))}/></>:<p>해당 자료 없음</p>}</details>})}</>
}
function PersonalIdentity({firm,day}:{firm:Row,day:string}){
 const [number,setNumber]=useState(''),action=useAction();
 const allowed=firm.company_consent===true&&firm.representative_consent===true;
 return <div><span>{number||identifier(firm)} </span>
 <button disabled={!allowed||action.busy} onClick={()=>number?setNumber(''):action.run(async()=>{
 const result=await api('companies/'+encodeURIComponent(firm.id)+'/resident-number?as_of='+day,'POST');setNumber(result.number)
 })}>{number?'뒷자리 가리기':'뒷자리 보기'}</button>{!allowed&&<small> 기업·대표자 동의 모두 필요</small>}{action.feedback}</div>
}
function PurchaseInvoices({id,day}:{id:string,day:string}){
 const d=useData(id+day,()=>api<Row[]>('companies/'+encodeURIComponent(id)+'/purchase-invoices?as_of='+day));
 return <section><h2>계약자별 세금계산서 수취 이력</h2>{d.value?<Table rows={d.value} cols={['contractor','contractor_name','buyer_business_no','year','quarter','filed','count','supply','vat','total']}/>:<Load error={d.error}/>}</section>
}
export function Detail({id,day,mode,back,deleted,edit}:{id:string,day:string,mode:string,back:()=>void,deleted:()=>void,edit:(f:string)=>void}){
 const path='companies/'+encodeURIComponent(id),q='?as_of='+day;
 const item=useData(id+day+mode,async()=>await Promise.all([api(path+q),api(path+'/rating'+q),api<Row[]>(path+'/peer-reference'+q),api(path+'/benchmark'+q),api(path+'/industry-benchmark'+q),mode==='sales'?api<Row[]>('contractors/'+id+'/sales'+q):Promise.resolve([]),mode==='sales'?api('contractors/'+id+'/insurance-data'+q):Promise.resolve(null)]));
 const action=useAction();if(!item.value)return <Load error={item.error}/>;
 const [f,r,peers,national,industry,sales,insurance]=item.value;
 return <><button onClick={back}>목록</button><h1>{f.name}{(f.demo_purpose||f.includes_short_trade)?<small style={{display:'block',fontSize:'14px',fontWeight:500,color:'#245886',marginTop:3}}>{[f.demo_purpose?f.demo_purpose+'번 시연':'',f.includes_short_trade?'1년 미만 포함':''].filter(Boolean).join(' · ')}</small>:null}</h1><p>설립일 {f.established||'미등록'}{f.role==='계약자'&&f.representative_birth?' · 대표자 생년월일 '+f.representative_birth:''}</p><p>{f.id} · {f.role} · {f.industry} · KSIC {f.ksic_code??'미확보'} {f.ksic_name} · {f.ksic_origin==='synthetic'?'가상 부여':f.ksic_origin==='user_entered'?'사용자 입력':'상세 미확보'}</p>
  {f.financials?.some((row:Row)=>row.source==='ccis_demo_reconstructed')&&<p className="note">시연용 재무제표 · CCIS 가상기업 생성 기준으로 복원한 자료입니다.</p>}
 <h3>기업 식별정보와 정보제공동의</h3>{f.business_no_synthetic&&<p className="note">시연용으로 부여한 가상 사업자등록번호입니다.</p>}<Table rows={[{...sourceCells(f),[identityLabel]:f.form==='개인'?<PersonalIdentity key={id+day} firm={f} day={day}/>:identifier(f)}]}/><p className="note">현재 보유한 기업 기본정보와 모형을 사용합니다. 재무·여신·매출 표에는 기준일까지 확인 가능한 자료가 표시됩니다.</p>
 {!mode&&<DesignEvidence key={id+day} id={id} day={day}/>}
 {mode==='sales'&&<Designer firm={f} short={!!f.includes_short_trade} key={id+day} id={id} day={day}/>}
 {mode==='financials'||mode==='loans'?<><Trends f={f} mode={mode} day={day}/><h3>기준일 원천자료 · 원</h3><Table rows={f[mode].map((row:Row)=>row.source==='ccis_demo_reconstructed'?{...row,source:'CCIS 복원 · 시연용'}:row)}/></>:mode==='sales'?<><button disabled={action.busy} onClick={()=>action.run(async()=>downloadJson('insurance_'+id+'_'+day+'.json',insurance))}>보험 연동 JSON 내려받기</button><Sales key={id+day} sales={sales} buyers={insurance?.buyers??[]}/>{insurance&&<BuyerInputs data={insurance}/>}</>:<Rating r={r}/>}
 {!mode&&f.role==='구매자'&&<PurchaseInvoices id={id} day={day}/>}
 {(!mode||mode==='financials')&&<Peers rows={peers} national={national} industry={industry}/>}
 <button className="primary" disabled={action.busy} onClick={()=>{const reason=prompt('평가 사유','개별 평가');if(reason!==null)action.run(async()=>{await api('ratings/evaluate','POST',{id,as_of:day,reason})},'평가 이력을 저장했습니다.')}}>개별 재평가</button>
 <button onClick={()=>edit(id)}>수정</button><button disabled={action.busy} onClick={()=>{if(confirm(f.name+' 기업을 논리삭제할까요?'))action.run(async()=>{await api(path,'DELETE');deleted()})}}>삭제</button>{action.feedback}</>
}
export function Editor({id,back}:{id:string,back:()=>void}){
 const result=useData(id,()=>Promise.all([api<Row[]>('ksic?scope=all'),id?api('companies/'+id+'/edit-data'):Promise.resolve({company:{id:'',name:'',role:'구매자',industry:'제조업',size:'중소기업',form:'법인',financials:[],loans:[],default:false},revision:''}),api('dataset-info')]));
 if(!result.value)return <Load error={result.error}/>;
 return <Form day={result.value[2].as_of} original={result.value[1].company} revision={result.value[1].revision} catalog={result.value[0]} creating={!id} back={back}/>
}
function Form({day,original,revision,catalog,creating,back}:{day:string,original:Row,revision:string,catalog:Row[],creating:boolean,back:()=>void}){
 const [v,set]=useState<Row>({...original}),[raw,setRaw]=useState<Record<string,string>>({financials:JSON.stringify(original.financials,null,2),loans:JSON.stringify(original.loans,null,2)}),a=useAction();
 const [section,choose]=useState(original.ksic??'C');
 const history:Row[]=original.consent_history??[];
 const latest=history.filter(x=>x.effective_on<=day).sort((a,b)=>b.effective_on.localeCompare(a.effective_on))[0];
 const initial=(key:string)=>latest?.[key]===true?'yes':latest?.[key]===false?'no':'';
 const [enterprise,setEnterprise]=useState(initial('company')),[rep,setRep]=useState(initial('representative'));
 const options=catalog.filter(x=>x.ksic===section),entries=Array.from(new Map(catalog.map(x=>[x.ksic,x.ksic_section_name])).entries()),selected=options.find(z=>z.ksic_code===v.ksic_code);
 function update(k:string,value:any){set(old=>({...old,[k]:value}))}
 return <form onSubmit={e=>{e.preventDefault();a.run(async()=>{const body:Row={};for(const field of ['established','representative_birth']){
  if(v[field]!==original[field])body[field]=v[field]||null;
 }for(const k of ['id','name','role','size','industry','form','default','ksic_code'])if(creating||v[k]!==original[k])body[k]=v[k];if(v.design_profile!==original.design_profile)body.design_profile=v.design_profile;if(v.form==='개인'&&(enterprise!==initial('company')||rep!==initial('representative'))){
 const state=(choice:string)=>choice===''?null:choice==='yes';
 body.consent_history=[...history.filter(x=>x.effective_on!==day),{effective_on:day,company:state(enterprise),representative:state(rep)}];
 }for(const k of ['financials','loans']){const value=JSON.parse(raw[k]);if(!Array.isArray(value))throw Error('원천자료는 배열이어야 합니다.');if(JSON.stringify(value)!==JSON.stringify(original[k]))body[k]=value}await api(creating?'companies':'companies/'+v.id+'?if_match='+revision,creating?'POST':'PATCH',body);back()})}}>
 <button type="button" onClick={back}>목록</button><h1>기업정보 {creating?'등록':'수정'}</h1><div className="card formgrid">
 {['id','name'].map(k=><label key={k}>{label(k)}<input required readOnly={k==='id'&&!creating} value={v[k]} onChange={e=>update(k,e.target.value)}/></label>)}
 {Object.entries({role:['계약자','구매자'],size:['중소기업','중견기업','대기업'],form:['법인','개인']}).map(([k,opts])=><label key={k}>{k==='form'?'기업 형태':label(k)}<select value={v[k]??''} onChange={e=>update(k,e.target.value)}><option value="">미확보</option>{opts.map(x=><option key={x}>{x}</option>)}</select></label>)}
 <label>설립일<input type="date" max={day} value={v.established??''} onChange={e=>update('established',e.target.value)}/></label>
 {v.role==='계약자'&&<label>대표자 생년월일<input type="date" max={day} value={v.representative_birth??''} onChange={e=>update('representative_birth',e.target.value)}/></label>}
 <p>{identityLabel} {original.form==='개인'?'상세 화면에서 확인':original.corporate_no??'—'}</p>
 <p>사업자등록번호 {original.business_no??'기업 형태에 따라 저장 시 가상 부여'}</p>
 <label>KSIC 대분류<select value={section} onChange={e=>{const key=e.target.value;choose(key);set({...v,industry:catalog.find(x=>x.ksic===key)!.industry,ksic_code:''})}}>{entries.map(([k,n])=><option key={k} value={k}>{k} · {n}</option>)}</select></label>
 <label>KSIC 세세분류<select required={creating||!!original.ksic_code||v.industry!==original.industry} value={v.ksic_code??''} onChange={e=>update('ksic_code',e.target.value)}><option value="">선택하세요</option>{options.map(z=><option key={z.ksic_code} value={z.ksic_code}>{z.ksic_code} {z.ksic_name}</option>)}</select></label></div>
 {v.form==='개인'&&<fieldset><legend>정보제공동의 · 적용일 {day}</legend><ConsentSelect label="기업 정보제공동의" value={enterprise} change={setEnterprise}/> <ConsentSelect label="대표자 정보제공동의" value={rep} change={setRep}/></fieldset>}
 <p>평가 업종 {v.industry} {selected&&' · '+[selected.ksic_division_name,selected.ksic_group_name,selected.ksic_class_name].join(' › ')}</p>
 <label><input type="checkbox" checked={v.default} onChange={e=>update('default',e.target.checked)}/> 현재 중대 부실</label>
 <ProfileInputs day={day} firm={v} onChange={p=>update('design_profile',p)}/>
 {original.head_office_id&&<p>재무·여신은 본점 {original.head_office_id}에서 수정합니다.</p>}
 {['financials','loans'].map(k=><details key={k}><summary>{k==='financials'?'재무':'여신'} 원천자료 편집</summary><p>금액은 원 단위 정수입니다. 미확보는 null로 입력하세요. {k==='financials'&&'보험 이자보상배율 산출에 사용할 감가상각·무형자산상각비 합계는 해당 연도의 depreciation_amortization에 입력하세요.'}</p><textarea readOnly={!!original.head_office_id} aria-label={k} value={raw[k]} onChange={e=>setRaw({...raw,[k]:e.target.value})}/></details>)}
 <button className="primary" disabled={a.busy}>저장</button> <button type="button" onClick={back}>취소</button>{a.feedback}</form>
}

function ConsentSelect({label,value,change}:{label:string,value:string,change:(value:string)=>void}){
 return <label>{label} <select value={value} onChange={e=>change(e.target.value)}><option value="">미확인</option><option value="yes">동의</option><option value="no">미동의</option></select></label>
}
