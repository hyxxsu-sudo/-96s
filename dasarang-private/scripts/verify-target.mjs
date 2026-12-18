// Only pass the non-secret fields listed here. Never supply tokens or full Site responses.
import {readFileSync} from 'node:fs';
const manifest=JSON.parse(readFileSync(new URL('../.openai/hosting.json',import.meta.url)));
const expected='appgprj_6b1f6a7ee09881918e61bd0fe86a6e9e';
const origin='https://dasarang-design-7q4k.frostywave64.chatgpt.site';
const [id,url,role,mode,others,write]=process.argv.slice(2);
function stop(reason){console.error(reason);process.exit(1)}
if(id!==expected||id!==manifest.project_id||url?.replace(/\/$/,'')!==origin)stop('기존 다사랑보험 사이트의 프로젝트 ID와 주소를 확인하세요.');
if(role!=='owner'||write!=='ready')stop('이 워크스페이스에서는 소유자 또는 쓰기 권한이 확인되지 않습니다. 사이트를 만든 워크스페이스로 전환한 뒤 다시 확인하세요.');
if(!['custom','public'].includes(mode)||mode!==(process.argv[8]||'public')||others!=='0')stop('소유자 외 공유 범위가 변경됐거나 확인되지 않았습니다. 최신 공개 설정을 확인하세요.');
if(manifest.d1!=='DB')stop('기존 인증 데이터베이스의 연결 설정을 확인하세요.');
console.log('다사랑보험 · 기존 주소, 소유자 권한, 공유 범위, 저장소 연결 확인');
