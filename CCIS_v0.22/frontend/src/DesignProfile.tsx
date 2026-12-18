import React, {useRef, useState} from 'react';
import {api,downloadJson,fmt,Load,Row,useAction,useData} from './shared';

const flags=['총차입금 / 매출액 70% 초과','EBITDA 이자보상배율 1 미만','전년 대비 매출액 30% 이상 감소',
 '6개월 보험사고율 상위 5개 세세업종','30일 이내 4개 이상 원장 인수','취소매출 비중 2% 이상','ACIS TV 4단계 이상 하락'];
const amounts:Record<string,string>={declaredRevenue:'재무 미확보 시 확인된 당기매출액',finance:'구매자금융보증잔액',trade:'무역금융보증잔액',buyerUsed:'구매자 전체 기인수 보험금액',used:'계약자 기존 총보험금액',usedRisk:'그중 위험기업 보험금액'};
const disposition:Record<string,string>={'':'미확인',clear:'추가 제외사유 없음',cash:'현금거래',legal:'법적변제의무 종결 (계약자 한도 반영)',deduct:'기타 제외 · 기준금액 차감',exclude:'기타 제외 · 기준금액 유지'};

function boolValue(value:any){return value==null?'':String(value)}
function parseBool(value:string){return value===''?null:value==='true'}

function WonInput({value,change}:{value?:number|null,change:(value:number|null)=>void}){
 return <input type="text" inputMode="numeric" value={value==null?'':value.toLocaleString('ko-KR')} onChange={e=>{
  const el=e.currentTarget, raw=el.value.replaceAll(',','');
  if(!/^\d*$/.test(raw)||Number(raw)>1e13)return;
  const count=el.value.slice(0,el.selectionStart??el.value.length).replaceAll(',','').length;
  change(raw===''?null:Number(raw));
  requestAnimationFrame(()=>{if(document.activeElement===el){
   let pos=0,n=0;
   while(pos<el.value.length&&n<count)if(el.value[pos++]!==',')n++;
   el.setSelectionRange(pos,pos);
  }});
 }}/>;
}

export function ProfileInputs({firm,day,onChange}:{firm:Row,day:string,onChange:(p:Row)=>void}){
 if(firm.head_office_id)return <p>보험 심사 원천은 본점 {firm.head_office_id}에서 관리합니다.</p>;
 const p:Row=firm.design_profile??{origin:'reviewed',effective:day,flags:Array(7).fill(null),pairUsed:{},screen:'',reason:''};
 const owner=firm.role==='계약자';
 const [contractor,setContractor]=useState('');
 function set(key:string,value:any){onChange({...p,[key]:value,origin:'reviewed',effective:day})}
 return <details><summary>보험설계 심사 원천자료</summary><p>확인한 값만 입력하세요. 빈칸은 미확인, 금액은 원 단위입니다. 재무제표가 있으면 그 매출액을 우선 적용합니다.</p>
 <div className="card formgrid">{(owner?['declaredRevenue','used','usedRisk']:['declaredRevenue','finance','trade','buyerUsed']).map(k=><label key={k}>{amounts[k]}<WonInput value={p[k]} change={v=>set(k,v)}/></label>)}</div>
 {!owner&&
 <><label>심사 확인사항 <select value={p.screen??''} onChange={e=>set('screen',e.target.value)}>{Object.entries(disposition).map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label>
 <label>심사 근거 <input value={p.reason??''} onChange={e=>set('reason',e.target.value)}/></label>
 <p>신용도 지표 1~3은 기준일에 공개된 재무제표에서 우선 계산합니다. 이자보상배율에는 감가상각·무형자산상각 합계가 필요합니다. 원자료가 부족할 때만 아래 확인값을 사용합니다.</p>
 {flags.map((name,i)=><label key={name}>{name} <select value={boolValue(p.flags[i])} onChange={e=>set('flags',p.flags.map((v:any,j:number)=>j===i?parseBool(e.target.value):v))}><option value="">미확인</option><option value="false">해당 없음</option><option value="true">해당</option></select></label>)}
 <fieldset><legend>계약자별 관계기업 여부</legend>{Object.entries(p.relationships??{}).map(([id,v])=><p key={id}>{id} · {v?'관계기업':'해당 없음'} <button type="button" onClick={()=>{const next={...p.relationships};delete next[id];set('relationships',next)}}>확인값 해제</button></p>)}
 <label>계약자 ID <input value={contractor} onChange={e=>setContractor(e.target.value.trim())}/></label>
 {[true,false].map(v=><button type="button" key={String(v)} disabled={!contractor} onClick={()=>{set('relationships',{...p.relationships,[contractor]:v});setContractor('')}}>{v?'관계기업':'해당 없음'}으로 기록</button>)}</fieldset>
 <PairAmounts key={firm.id} values={p.pairUsed??{}} change={v=>set('pairUsed',v)}/></>}
 </details>;
}
function PairAmounts({values,change}:{values:Record<string,number>,change:(v:Record<string,number>)=>void}){
 const [key,setKey]=useState('');
 return <fieldset><legend>동일 계약자·구매자 기인수액</legend>
 {Object.entries(values).map(([id,value])=><label key={id}>{id} <WonInput value={value} change={v=>{
 const next={...values};if(v===null)delete next[id];else next[id]=v;change(next);
 }}/></label>)}<label>계약자 ID <input value={key} onChange={e=>setKey(e.target.value.trim())}/></label>
 <button type="button" disabled={!key||Object.prototype.hasOwnProperty.call(values,key)} onClick={()=>{change({...values,[key]:0});setKey('')}}>확인된 0원으로 추가</button></fieldset>;
}

export function Designer({id,day,short,firm}:{id:string,day:string,short:boolean,firm:Row}){
 const [record,setRecord]=useState<Row|null>(null), frame=useRef<HTMLIFrameElement>(null), a=useAction();
 return <section><h2>다사랑보험 자동 설계</h2>
 <button type="button" disabled={a.busy} onClick={()=>a.run(async()=>{
 const c=await api('contractors/'+encodeURIComponent(id)+'/design-inputs?as_of='+day);
 setRecord({...c,representative:firm.representative,corporateNo:firm.corporate_no});
 })}>{record?'CCIS 자료 다시 불러오기':'설계 프로그램 열기'}</button>{a.feedback}
 {record&&<><p>{record.name}{record.demoPurpose?' · '+record.demoPurpose+'번 시연':''}{short?' (1년 미만 포함)':''} · {day} · 사업장 {fmt(record.buyers.length)}곳</p>
 <button type="button" onClick={()=>downloadJson('CCIS_설계원천_'+id+'_'+day+'.json',{format:'ccis-design-source',version:1,contract:record})}>설계 원천 JSON 내려받기</button>
 <iframe ref={frame} key={JSON.stringify(record)} title="다사랑보험 자동 설계" style={{width:'100%',height:'80vh',border:'1px solid #ddd'}} src="/static/designer.html?ccis=1" onLoad={()=>frame.current?.contentWindow?.postMessage({type:'ccis-design',contract:record},location.origin)}/></>}
 </section>;
}

export function DesignEvidence({id,day}:{id:string,day:string}){
 const e=useData(id+day,()=>api('companies/'+encodeURIComponent(id)+'/design-evidence?as_of='+day));
 if(!e.value)return <Load error={e.error}/>;
 const {head,model,record,flags:automatic,fiscal,scenario}=e.value;
 const money=(v:any)=>v==null?'미확인':fmt(v)+'원';
 return <details><summary>보험설계 원천·산출 근거</summary><p>본점 {head} · {fiscal??'재무 미확보'} · {day} 기준</p>
 <p>{automatic.map((v:any,i:number)=>flags[i]+' '+(v==null?'미확인':v?'해당':'해당 없음')).join(' / ')}</p>
 {model?.trace?<><p>원천 연동 시연 · {model.trace.month} 보증부 대출잔액 {money(model.trace.guaranteed)} × 구매자금융 {model.trace.financePercent}% / 무역금융 {model.trace.tradePercent}% = {money(model.finance)} / {money(model.trade)}</p>
 <p>{model.trace.year}년 본점 매출채권 {money(model.trace.receivables)} × {model.trace.receivablePercent}% = 기인수 시연 총액 {money(model.buyerUsed)}. 계약자별 최근 4분기 거래 비중으로 배분합니다.</p>
 {Object.entries(model.pairUsed??{}).map(([owner,v])=><p key={owner}>{owner} · 거래액 {money(model.trace.weights[owner])} / {money(model.trace.totalWeight)} · 배분액 {money(v)}</p>)}</>:model?<p>계약자 기인수 시연 총액 {money(model.used)} · 그중 위험기업 금액 {money(model.usedRisk)}</p>:scenario?<p>개별 배분 대상에 포함되지 않아 시연 잔액은 0원입니다.</p>:<p>적용된 배분 산식이 없습니다.</p>}
 {Object.keys(record).length>0&&<p>CCIS 심사 확인일 {record.effective} · {Object.entries(amounts).filter(([k])=>record[k]!=null).map(([k,l])=>l+' '+money(record[k])).join(' / ')}</p>}
 </details>
}
