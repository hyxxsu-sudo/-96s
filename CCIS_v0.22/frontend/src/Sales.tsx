import {useState} from 'react';
import {identifier,relatedLabel} from './Insurance';
import {Row,Table} from './shared';

export function Sales({sales,buyers}:{sales:Row[],buyers:Row[]}) {
 const [period,setPeriod]=useState('recent');
 if(!sales.length)return <section><h2>매출처별 분기 매출</h2><p>기준일까지 신고된 매출이 없습니다.</p></section>;

 const byId=new Map(buyers.map(buyer=>[buyer.buyer_id,buyer]));
 const years=[...new Set<number>(sales.map(sale=>sale.year))].sort((a,b)=>b-a);
 const latest=sales.reduce((max,sale)=>Math.max(max,sale.year*4+sale.quarter-1),0);
 const periods=[1,2,3,4].map(quarter=>{
   const year=period==='recent' ? Math.floor((latest-quarter+1)/4) : Number(period);
   return {year,quarter,label:year+'년 '+quarter+'분기'};
 });
 const columns=[...periods].sort((a,b)=>a.year-b.year||a.quarter-b.quarter).map(p=>p.label);
 const rows=new Map<string,Row>();
 const identity='법인등록번호(주민등록번호)';
 const total='4개 분기 합계';
 const details=sales.map(({invoice_buyer,...sale})=>{
   const buyer=invoice_buyer??byId.get(sale.buyer);
   const info={buyer:sale.buyer,매출처명:invoice_buyer?.name??buyer?.company,
     [identity]:buyer ? identifier(buyer) : null,buyer_business_no:sale.buyer_business_no,
     관계기업:byId.has(sale.buyer)?relatedLabel(byId.get(sale.buyer)?.is_related_company):'—'};
   const p=periods[sale.quarter-1];
   if(p.year===sale.year){
     let row=rows.get(sale.buyer);
     if(!row){
       row={...info,...Object.fromEntries(columns.map(key=>[key,null])),[total]:0};
       rows.set(sale.buyer,row);
     }
     row[p.label]=(row[p.label]??0)+sale.total;
     row[total]+=sale.total;
   }
   return {...info,...sale,year:String(sale.year)};
 });
 return <section aria-label="매출처별 분기 매출">
   <h2>매출처별 분기 매출</h2>
   <label>조회 기간 <select value={period} onChange={e=>setPeriod(e.target.value)}>
     <option value="recent">최근 4개 분기</option>
     {years.map(year=><option key={year} value={year}>{year}년</option>)}
   </select></label>
   <p className="note">부가세 포함 · 원 단위 · 신고 자료가 없는 분기는 ‘—’로 표시합니다.</p>
   <Table key={period} rows={[...rows.values()]} sumColumns={[...columns,total]}/>
   <details><summary>신고 완료 세금계산서 상세 내역</summary><Table rows={details}/></details>
 </section>;
}
