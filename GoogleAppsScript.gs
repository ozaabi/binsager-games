// Deploy as a NEW VERSION of the existing web app deployment, with existing
// GAME_SECRET and SHEET_ID. Old V7.1 clients remain compatible.
// No deletion of rows, no player names/tokens/answers, and no public read.
function doPost(e) {
  const out=x=>ContentService.createTextOutput(JSON.stringify(x)).setMimeType(ContentService.MimeType.JSON);
  const props=PropertiesService.getScriptProperties();
  let d;try{d=JSON.parse(e.postData.contents)}catch(_){return out({ok:false,error:'Invalid request'})}
  if(!props.getProperty('GAME_SECRET')||d.secret!==props.getProperty('GAME_SECRET'))return out({ok:false,error:'Unauthorized'});
  const v2=d.protocol===2, reply=x=>out(v2?Object.assign({protocol:2},x):x);
  const lock=LockService.getScriptLock();
  try{
    lock.waitLock(20000);
    const ss=SpreadsheetApp.openById(props.getProperty('SHEET_ID'));
    const sh=ss.getSheetByName('History')||ss.insertSheet('History');
    if(!sh.getLastRow())sh.appendRow(['Key','Used UTC milliseconds']);
    const now=Date.now(),cutoff=now-604800000;
    const rows=sh.getLastRow()>1?sh.getRange(2,1,sh.getLastRow()-1,2).getValues():[];
    const used=new Map();
    rows.forEach(r=>{const k=String(r[0]),t=Number(r[1]);if(Number.isFinite(t)&&t>0)used.set(k,Math.max(t,used.get(k)||0))});
    if(v2&&d.op==='availability'){
      if(!Array.isArray(d.keys)||d.keys.length>30000||d.keys.some(k=>typeof k!=='string'||k.length>500))return reply({ok:false,code:'invalid'});
      const found=Object.create(null);
      d.keys.forEach(k=>{if(used.has(k))found[k]=used.get(k)});
      return reply({ok:true,used:found});
    }
    if(!Array.isArray(d.candidates)||d.candidates.length>15000||d.candidates.some(c=>!Array.isArray(c.keys)||!c.keys.length||c.keys.length>10||c.keys.some(k=>typeof k!=='string'||k.length>500)))return reply({ok:false,code:'invalid'});
    const last=c=>Math.max(...c.keys.map(k=>used.get(k)||0));
    const fresh=d.candidates.filter(c=>last(c)<=cutoff);
    const permitted=fresh.length?fresh:(v2&&d.allowOld===true?d.candidates:[]);
    let chosen=null, oldest=Infinity;
    for(const c of permitted){const t=v2?last(c):0;if(t<oldest){chosen=c;oldest=t}}
    if(!chosen)return reply({ok:false,code:'exhausted',error:'انتهت الأسئلة المتاحة لهذا الأسبوع'});
    sh.getRange(sh.getLastRow()+1,1,chosen.keys.length,2).setValues(chosen.keys.map(k=>[k,now]));
    SpreadsheetApp.flush();
    return reply({ok:true,id:chosen.id});
  }catch(_){return reply({ok:false,code:'storage',error:'تعذر حفظ سجل الأسئلة'})}
  finally{if(lock.hasLock())lock.releaseLock()}
}
