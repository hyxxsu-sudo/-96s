// Offline release assembly. Secret is accepted only via hidden stdin.
// Usage: node scripts/seal-release.cjs <unpacked handoff root> [--verify]
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),zlib=require('node:zlib');
const {compose,makeWorker}=require('./compose.cjs');
const {execFileSync}=require('node:child_process');
const read=f=>fs.readFileSync(f,'utf8');
const root=path.resolve(process.argv[2]);
const worker=path.resolve(__dirname,'../worker/index.js');
const html=read(path.join(root,'designer.html'));
if(html!==read(path.join(root,'CCIS_v0.22/static/designer.html')))throw Error('Source mismatch');
const catalog=JSON.parse(html.split('id="ccis-catalog">')[1].split('</script>')[0]);
const sites=Object.values(catalog).flatMap(c=>c.buyers.map(b=>c.code+'-'+b.siteCode));
if(Object.keys(catalog).length!==10||sites.length!==172||new Set(sites).size!==172)throw Error('CCIS link mismatch');
const page=compose(html);
const terminal=process.stdin.isTTY;
if(terminal){execFileSync('stty',['-echo'],{stdio:['inherit','ignore','ignore']});console.log('Ready for hidden input');}
require('node:readline').createInterface({input:process.stdin,terminal:false}).once('line',line=>{
 try{
  const key=Buffer.from(line.trim(),'base64');
  if(key.length!==32)throw Error('Invalid key length');
  const target=process.argv[3]==='--verify'?path.resolve(__dirname,'../dist/server/index.js'):worker;
  const source=target===worker?makeWorker(key,page,read(worker)):read(target);
  const blob=Buffer.from(JSON.parse(source.split('const sealed=').at(-1).split(';')[0]),'base64');
  const dec=crypto.createDecipheriv('aes-256-gcm',key,blob.subarray(0,12));dec.setAuthTag(blob.subarray(-16));
  const plain=zlib.gunzipSync(Buffer.concat([dec.update(blob.subarray(12,-16)),dec.final()])).toString();
  if(plain!==page||!source.includes('env.DASARANG_PAGE_V11')||source.includes('id="ccis-catalog"')||source.includes(line.trim()))throw Error('Unexpected output');
  if(target===worker)fs.writeFileSync(worker,source);
  console.log('PASS encrypted release, 172 CCIS links, full HTML verified',crypto.createHash('sha256').update(plain).digest('hex'));
 }catch(e){console.error('Release verification failed');process.exitCode=1;}
 finally{if(terminal)execFileSync('stty',['echo'],{stdio:['inherit','ignore','ignore']});process.exit(process.exitCode||0);}
});
