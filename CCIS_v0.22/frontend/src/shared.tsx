import React, {useEffect,useState} from 'react';

export type Row = Record<string, any>;
export const names: Record<string,string> = {id:'기업 ID',name:'기업명',form:'기업 형태',business_no:'사업자등록번호',contractor:'계약자 ID',contractor_name:'계약자명',count:'매수',buyer_business_no:'매출처 사업자등록번호',role:'기업 구분',size:'규모',industry:'평가 업종',ksic_code:'세세분류 코드',ksic_name:'세세분류명',company_id:'기업 ID',year:'결산연도',available:'입수일',month:'기준월',bank:'금융기관',balance:'여신잔액',limit:'여신한도',overdue:'연체금액',days:'연체일수',assets:'자산',liabilities:'부채',equity:'자본',revenue:'매출액',operating_profit:'영업이익',net_income:'당기순이익',buyer:'매출처',quarter:'분기',supply:'공급가액',vat:'부가세',total:'합계',filed:'신고완료일',display_rating:'신용등급',as_of:'평가 기준일',evaluated_at:'평가 시각',version:'모형 버전',change_reason:'평가 사유',debt_equity:'부채비율',equity_assets:'자기자본비율',borrowings_assets:'차입금의존도',current_ratio:'유동비율',quick_ratio:'당좌비율',operating_margin:'영업이익률',roa:'총자산순이익률',net_margin:'순이익률',revenue_growth:'매출성장률',asset_growth:'자산성장률',ppe_growth:'유형자산증가율',receivables_turnover:'매출채권회전율',asset_turnover:'자산회전율',interest_coverage:'이자보상',cfo_debt:'영업현금흐름/차입금',delinquency:'연체',balance_change:'잔액변동',utilization:'한도소진',concentration:'기관구조',unsecured_mix:'유형구성',repayment:'상환안정',scope:'재무제표 구분'};
export const label=(key:string)=>names[key]??key;
export const fmt=(n:number|null|undefined,digits=2)=>n==null?'미확보':n.toLocaleString('ko-KR',{maximumFractionDigits:digits});
export const percent=(r:number|null)=>r==null?'미산정':fmt(r*100)+'%';
export let token='';
export function session(value:string){token=value}
// Only clean name fields in display responses. Preserve exported data and audit history on disk.
function cleanCompanyLabels(value:unknown):void{
 if(!value||typeof value!=='object')return;
 for(const [k,v] of Object.entries(value)){
  if(typeof v==='string'&&['name','company','contractor_name','buyer_name','siteName','company_name','매출처명'].includes(k)){
   (value as Row)[k]=v.replace(/\s*\(가상\)/g,'');
  }else if(v&&typeof v==='object')cleanCompanyLabels(v);
 }
}
export async function api<T=Row>(path:string,method='GET',body?:unknown):Promise<T>{
 const res=await fetch('/api/'+path,{method,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
 const data=await res.json();
 if(!res.ok){if(res.status===401 && path!=='login'){session('');window.dispatchEvent(new Event('expired'))}throw Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail))}
 if(method==='GET'&&path.split('?')[0]!=='export')cleanCompanyLabels(data);
 return data;
}
export function useData<T>(key:string,load:()=>Promise<T>){
 const [state,set]=useState<{key:string,value?:T,error?:string}>({key:''});
 useEffect(()=>{let active=true;load().then(value=>{if(active)set({key,value})},reason=>{if(active)set({key,error:String(reason.message??reason)})});return()=>{active=false}},[key]);
 return key===state.key?state:{key};
}
const collator=new Intl.Collator('ko',{numeric:true,sensitivity:'base'});
function cellText(value:any):string{
 if(React.isValidElement<{children?:React.ReactNode}>(value))return React.Children.toArray(value.props.children).map(cellText).join('');
 return value==null?'미확보':String(value);
}
function compare(a:any,b:any,descending:boolean){
 const missing=(v:any)=>v==null||['미확보','미산정','—'].includes(v);
 if(missing(a)||missing(b))return Number(missing(a))-Number(missing(b));
 const left=cellText(a),right=cellText(b);
 const numeric=/^-?[\d,]+(?:\.\d+)?(?:%|배)?$/;
 const asNumber=(s:string)=>Number(s.replace(/[,％%배]/g,''));
 const diff=numeric.test(left)&&numeric.test(right)?asNumber(left)-asNumber(right):collator.compare(left,right);
 return descending?-diff:diff;
}
export function Table({rows,cols,paged=false,pageKey='',countLabel,sumColumns}:{rows:Row[],cols?:string[],paged?:boolean,pageKey?:string,countLabel?:string,sumColumns?:string[]}){
 const [filters,setFilters]=useState<Record<string,string>>({}),[show,showFilters]=useState(false);
 const [sort,setSort]=useState({key:'',desc:false}),[page,go]=useState(0);
 useEffect(()=>go(0),[pageKey]);
 const keys=cols??Array.from(new Set(rows.flatMap(Object.keys)));
 const display=(key:string,value:any)=>sumColumns?.includes(key)&&value==null?'—':cellText(value);
 const selected=rows.filter(row=>keys.every(k=>!filters[k]||display(k,row[k])===filters[k]));
 if(sort.key)selected.sort((a,b)=>compare(a[sort.key],b[sort.key],sort.desc));
 const index=Math.min(page,Math.max(0,Math.ceil(selected.length/25)-1));
 const visible=paged?selected.slice(index*25,index*25+25):selected;
 const active=Object.values(filters).some(Boolean);
 const interactive=paged||rows.length>1||active;
 if(!rows.length)return <p className="note">확보된 자료가 없습니다.</p>;
 return <>{interactive&&<div className="tabletools"><button aria-expanded={show} onClick={()=>showFilters(!show)}>열 필터{active?' · 적용 중':''}</button>
 {(active||sort.key)&&<button onClick={()=>{setFilters({});setSort({key:'',desc:false});go(0)}}>필터·정렬 초기화</button>}
 {(countLabel||active)&&<span role="status">{countLabel??'조회 결과'} {selected.length}개</span>}</div>}
 <div className="wrap"><table><thead><tr>{keys.map(k=><th key={k} scope="col" aria-sort={sort.key!==k?'none':sort.desc?'descending':'ascending'}>
 {interactive?<button className="sortcol" aria-label={label(k)+' '+(sort.key===k&&!sort.desc?'내림차순':'오름차순')+' 정렬'} onClick={()=>{setSort({key:k,desc:sort.key===k&&!sort.desc});go(0)}}>{label(k)} <span aria-hidden="true">{sort.key===k?(sort.desc?'▼':'▲'):'↕'}</span></button>:label(k)}
 {show&&<select className="colfilter" aria-label={label(k)+' 필터'} value={filters[k]??''} onChange={e=>{setFilters({...filters,[k]:e.target.value});go(0)}}>
 <option value="">전체</option>{Array.from(new Set([...rows.map(row=>display(k,row[k])),...(filters[k]?[filters[k]]:[])])).sort((a,b)=>compare(a,b,false)).map(v=><option key={v} value={v}>{v}</option>)}</select>}</th>)}</tr></thead>
 <tbody>{visible.map((r,i)=><tr key={i}>{keys.map(k=><td key={k}>{React.isValidElement(r[k])?r[k]:typeof r[k]==='number'?fmt(r[k],4):display(k,r[k])}</td>)}</tr>)}{!visible.length&&<tr><td colSpan={keys.length}>필터 조건에 맞는 자료가 없습니다.</td></tr>}</tbody>
 {sumColumns&&<tfoot><tr>{keys.map((key,index)=>{
   if(index===0)return <th scope="row" key={key}>합계</th>;
   if(!sumColumns.includes(key))return <td key={key}/>;
   const values=selected.map(row=>row[key]).filter((v):v is number=>typeof v==='number');
   return <td key={key}>{values.length?fmt(values.reduce((sum,v)=>sum+v,0),0):'—'}</td>;
 })}</tr></tfoot>}</table></div>
 {paged&&<Pager page={index} count={selected.length} go={go}/>}</>
}
export function Load({error}:{error?:string}){return <p role="status" className={error?'error':'note'}>{error??'자료를 불러오는 중입니다…'}</p>}
export function Cards({items}:{items:[string,React.ReactNode][]}){return <div className="cards">{items.map(([k,v])=><div className="card" key={k}><small>{k}</small><div className="kpi">{v}</div></div>)}</div>}
export function Pager({page,count,go}:{page:number,count:number,go:(n:number)=>void}){return <div className="pager"><button disabled={!page} onClick={()=>go(page-1)}>이전</button><span>{page+1} / {Math.max(1,Math.ceil(count/25))}</span><button disabled={(page+1)*25>=count} onClick={()=>go(page+1)}>다음</button></div>}
export function useAction(){
 const [message,set]=useState(''),[busy,wait]=useState(false);
 const lock=React.useRef(false);
 async function run(fn:()=>Promise<void>,success=''){if(lock.current)return;lock.current=true;wait(true);set('');try{await fn();set(success)}catch(e){set(String((e as Error).message))}finally{lock.current=false;wait(false)}}
 return {run,busy,feedback:<p role="status">{busy?'처리 중…':message}</p>}
}

export function downloadJson(filename:string,data:unknown){
 const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
 const link=document.createElement('a');
 link.href=url;
 link.download=filename;
 link.click();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
}
