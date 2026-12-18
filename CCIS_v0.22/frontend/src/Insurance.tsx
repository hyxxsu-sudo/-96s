import {Row,Table} from './shared';

function consentText(value:boolean|null,form:string|null){
 if(value==null)return form==='법인'?'해당 없음':'미확인';
 return value?'동의':'미동의';
}
export function identifier(row:Row){
 return row.form==='개인'&&row.resident_birth_prefix?row.resident_birth_prefix+'-•••••••':row.corporate_no??'해당 없음';
}
export const identityLabel='법인등록번호 / 주민등록번호';
export function relatedLabel(value:boolean|null|undefined){
 return value==null?'미확인':value?'여':'부';
}
export function sourceCells(row:Row){
 return {'기업 형태':row.form==='개인'?'개인기업':row.form,[identityLabel]:identifier(row),'사업자등록번호':row.business_no,'본점 ID':row.head_office_id??'—','KSIC 대분류':row.ksic,'세세분류 코드':row.ksic_code,'세세분류명':row.ksic_name,
         '기업 동의':consentText(row.company_consent,row.form),'대표자 동의':consentText(row.representative_consent,row.form),
         '동의 적용일':row.consent_effective_on??'—'};
}
export function BuyerInputs({data}:{data:Row}){
 return <section><h2>설계 시뮬레이터 전달 자료</h2><p>거래 구매자 {data.buyers.length}개</p>
 <Table rows={data.buyers.map((row:Row)=>({id:row.buyer_id,name:row.company,관계기업:relatedLabel(row.is_related_company),...sourceCells(row),'최근 4분기 매출(VAT 포함)':row.annual_sales_vat_included}))}/></section>
}
