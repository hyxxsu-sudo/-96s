import {identifier,identityLabel} from './Insurance';
import React,{useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {api,Cards,Load,percent,Row,session,Table,useAction,useData} from './shared';
import {Detail,Editor} from './Company';
import {Dart,History,Observations,Quality,Settings,Transfer} from './Admin';

const navigation=[['dashboard','대시보드'],['companies','기업정보'],['financials','재무정보'],['loans','여신정보'],['sales','매출정보'],['history','신용평가 이력'],['observations','관측 시점 복원'],['quality','업종 데이터 품질'],['dart','DART 공시'],['transfer','JSON 입출력'],['settings','시스템 설정']];
function Dashboard({rows,day}:{rows:Row[],day:string}){
 const a=useAction();
 return <><h1>기업신용 현황</h1><p className="note">활성 기업 {rows.length}개 · {day}</p><Cards items={['TV','NTV','NR'].map(t=>[t==='NR'?'무등급':t+' 평가',rows.filter(x=>x.rating_type===t).length+'개'])}/>
 <section className="riskgrid">{['TV','NTV'].map(type=><div key={type} className="card"><h2>{type} 등급 분포</h2>{Array.from({length:10},(_,i)=>{const grade=type+(i+1),n=rows.filter(x=>x.display_rating===grade).length;return <div key={grade} className="barline"><span>{grade}</span><progress value={n} max={Math.max(1,rows.length)}/><span>{n}개</span></div>})}</div>)}</section>
 <p>중대 부실 {rows.filter(x=>x.default_flag).length}개 · 현재 연체 제한 {rows.filter(x=>x.reasons.includes('현재 연체')).length}개</p><button className="primary" disabled={a.busy} onClick={()=>{if(confirm('현재 기준일로 전체 평가 이력을 저장할까요?'))a.run(async()=>{await api('ratings/evaluate-all','POST',{as_of:day,reason:'관리자 일괄 평가'})},'일괄 평가 이력을 저장했습니다.')}}>일괄 평가</button>{a.feedback}</>
}
function CompanyList({rows,tab,open,add}:{rows:Row[],tab:string,open:(id:string)=>void,add:()=>void}){
 const [query,set]=useState(''),[role,setRole]=useState(''),[type,setType]=useState('');
 const filtered=rows.filter(x=>(tab!=='sales'||x.role==='계약자')&&(!role||x.role===role)&&(!type||x.rating_type===type)&&[x.id,x.name,x.demo_purpose?`${x.demo_purpose}번 시연`:'',x.includes_short_trade?'1년 미만 포함':'',x.corporate_no,x.corporate_no?.replaceAll('-',''),x.business_no,x.business_no?.replaceAll('-',''),x.ksic,x.ksic_code,x.ksic_name].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
 return <><h1>{navigation.find(n=>n[0]===tab)?.[1]} 조회</h1><div className="toolbar"><input id="search" aria-label="기업명, ID, 사업자등록번호 또는 KSIC 검색" placeholder="기업명 / ID / 법인·사업자등록번호 / KSIC 검색" value={query} onChange={e=>{set(e.target.value)}}/>
 <select aria-label="기업 구분" value={role} onChange={e=>{setRole(e.target.value)}}>{['','계약자','구매자'].map(x=><option key={x} value={x}>{x||'전체 구분'}</option>)}</select>
 <select aria-label="평가 유형" value={type} onChange={e=>{setType(e.target.value)}}>{['','TV','NTV','NR'].map(x=><option key={x} value={x}>{x||'전체 평가 유형'}</option>)}</select><button onClick={add}>기업 추가</button></div>
 {filtered.length?<Table paged countLabel="검색 결과" pageKey={JSON.stringify([query,role,type])} rows={filtered.map(x=>({id:x.id,name:<button className="companylink" onClick={()=>open(x.id)}>{x.name}{(x.demo_purpose||x.includes_short_trade)?<small style={{display:'block',fontSize:'14px',fontWeight:500,color:'#245886',marginTop:3}}>{[x.demo_purpose?x.demo_purpose+'번 시연':'',x.includes_short_trade?'1년 미만 포함':''].filter(Boolean).join(' · ')}</small>:null}</button>,role:x.role,form:x.form==='개인'?'개인기업':x.form,[identityLabel]:identifier(x),business_no:x.business_no,설립일:x.established||"—",본점ID:x.head_office_id??'—',industry:x.industry,세세분류:[x.ksic_code,x.ksic_name].filter(Boolean).join(' ')||'미확보',display_rating:x.display_rating,PD:percent(x.pd_1year)}))}/>:<p>검색 조건에 맞는 기업이 없습니다.</p>}</>
}
function Workspace({exit}:{exit:()=>void}){
 const [tab,setTab]=useState('dashboard'),[day,setDay]=useState(''),[max,setMax]=useState(''),[revision,bump]=useState(0),[id,open]=useState(''),[editor,edit]=useState<string|null>(null),[error,fail]=useState('');
 async function refresh(){const d=await api('dataset-info');setDay(d.as_of);setMax(d.as_of);bump(n=>n+1)}
 useEffect(()=>{refresh().catch(e=>fail(e.message))},[]);
 const listing=['companies','financials','loans','sales'].includes(tab),needsList=listing||tab==='dashboard';
 const d=useData(day+revision+String(needsList),()=>day&&needsList?api<Row[]>('companies?as_of='+day):Promise.resolve([]));
 function navigate(t:string){setTab(t);open('');edit(null)}
 const done=()=>{edit(null);open('');bump(n=>n+1)};
 return <div id="shell"><aside><h2>CCIS <small>v0.22</small></h2><small>기업신용정보 시스템</small>{navigation.map(([k,v])=><button key={k} className={k===tab?'active':''} aria-current={k===tab?'page':undefined} onClick={()=>navigate(k)}>{v}</button>)}<button onClick={async()=>{try{await api('logout','POST')}finally{exit()}}}>로그아웃</button></aside>
 <main><header><small>가상 데이터 · 해커톤용 신용평가</small><label>평가 기준일 <input id="asof" type="date" max={max} value={day} onChange={e=>{if(e.target.value&&e.target.value<=max)setDay(e.target.value)}}/></label></header>
 {error?<Load error={error}/>:!day?<Load/>:listing?<>{/* Keep filters and pagination when returning from detail. */}
 <div hidden={!!id||editor!==null}>{d.value?<CompanyList key={tab} tab={tab} rows={d.value} open={open} add={()=>edit('')}/>:<Load error={d.error}/>}</div>
 {editor!==null?<Editor key={editor} id={editor} back={done}/>:id?<Detail key={id} id={id} day={day} mode={tab==='companies'?'':tab} back={()=>open('')} deleted={done} edit={edit}/>:null}</>:
 tab==='dashboard'?(d.value?<Dashboard rows={d.value} day={day}/>:<Load error={d.error}/>):tab==='history'?<History/>:tab==='observations'?<Observations/>:tab==='quality'?<Quality/>:tab==='dart'?<Dart day={day}/>:tab==='transfer'?<Transfer changed={refresh}/>:<Settings day={day} changed={refresh} exit={exit}/>}</main></div>
}
function App(){
 const [rotate,setRotate]=useState(false),[nextPassword,setNext]=useState(''),[logged,inSession]=useState(false),[pw,setPw]=useState(''),[notice,setNotice]=useState(''),a=useAction();
 function exit(){session('');setPw('');setNext('');setRotate(false);inSession(false)}
 useEffect(()=>{function expired(){exit();setNotice('세션이 만료되었습니다. 다시 로그인하세요.')}window.addEventListener('expired',expired);return()=>window.removeEventListener('expired',expired)},[]);
 if(rotate)return <main className="loginbox"><h1>초기 비밀번호 변경</h1><form onSubmit={e=>{e.preventDefault();a.run(async()=>{await api('password','POST',{old:pw,new:nextPassword});exit();setNotice('새 비밀번호로 로그인하세요.')})}}><label>새 비밀번호 (12~128자) <input autoFocus required type="password" minLength={12} maxLength={128} autoComplete="new-password" value={nextPassword} onChange={e=>setNext(e.target.value)}/></label><button disabled={a.busy}>변경</button></form>{a.feedback}</main>;
 if(logged)return <Workspace exit={exit}/>;
 return <main className="loginbox"><h1>CCIS</h1><p>기업신용정보 시스템 · 관리자 로그인</p><form onSubmit={e=>{e.preventDefault();a.run(async()=>{const r=await api('login','POST',{password:pw});session(r.token);setNotice('');if(r.must_change_password){setRotate(true)}else{setPw('');inSession(true)}})}}><label>관리자 비밀번호 <input autoFocus required id="pw" type="password" autoComplete="current-password" value={pw} onChange={e=>setPw(e.target.value)}/></label><button className="primary" disabled={a.busy}>로그인</button></form>{notice}{a.feedback}</main>
}
createRoot(document.getElementById('root')!).render(<App/>);
