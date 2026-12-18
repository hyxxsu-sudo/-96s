// Local handoff helper. No credentials, files, or publication by default.
const crypto=require('node:crypto'),zlib=require('node:zlib');
const {extraHead,extraBody,lock}=require('./web-only.json');
function compose(text){
 for(const end of ['</head>','</span></div></header>','</body>'])if(text.split(end).length!==2)throw Error("Check HTML marker "+end);
 return text.replace('</head>',extraHead+'</head>').replace('</span></div></header>','</span>'+lock+'</div></header>').replace('</body>',extraBody+'</body>');
}
function makeWorker(key,html,worker){
 if(!Buffer.isBuffer(key)||key.length!==32)throw Error('32-byte key required');
 const marker='// sealed payload';
 if(worker.split(marker).length!==2)throw Error('Check Worker template');
 const iv=crypto.randomBytes(12),aes=crypto.createCipheriv('aes-256-gcm',key,iv);
 const blob=Buffer.concat([iv,aes.update(zlib.gzipSync(html)),aes.final(),aes.getAuthTag()]);
 return worker.split(marker)[0]+marker+'\nconst sealed='+JSON.stringify(blob.toString('base64'))+';\n';
}
module.exports={compose,makeWorker};
