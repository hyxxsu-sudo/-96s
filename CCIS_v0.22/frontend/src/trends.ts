import type {Row} from './shared';

export function trendRows(f:Row,mode:string,day:string):Row[]{
 if(mode==='financials')return f.financials.filter((v:Row)=>v.available<=day).sort((a:Row,b:Row)=>a.year-b.year).map((v:Row)=>({period:String(v.year),revenue:v.revenue,operating_profit:v.operating_profit,assets:v.assets,liabilities:v.liabilities}));
 const months:Record<string,Row>={};
 for(const v of f.loans){if(v.month>day||(v.available??v.month)>day)continue;const row=months[v.month]??={period:v.month,balance:0,overdue:0};for(const k of ['balance','overdue'])row[k]=row[k]==null||v[k]==null?null:row[k]+v[k]}
 return Object.values(months).sort((a,b)=>a.period.localeCompare(b.period)).slice(-12)
}
