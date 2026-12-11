// Set Script Properties GAME_SECRET and SHEET_ID before deploying.
function doPost(e) {
  const out = x => ContentService.createTextOutput(JSON.stringify(x)).setMimeType(ContentService.MimeType.JSON);
  const props = PropertiesService.getScriptProperties();
  let d; try { d=JSON.parse(e.postData.contents); } catch (_) { return out({ok:false,error:'Invalid request'}); }
  if (!props.getProperty('GAME_SECRET') || d.secret !== props.getProperty('GAME_SECRET')) return out({ok:false,error:'Unauthorized'});
  const lock=LockService.getScriptLock();
  try {
    lock.waitLock(20000);
    const ss=SpreadsheetApp.openById(props.getProperty('SHEET_ID'));
    const sh=ss.getSheetByName('History') || ss.insertSheet('History');
    if (!sh.getLastRow()) sh.appendRow(['Key','Used UTC milliseconds']);
    const now=Date.now(), cutoff=now-604800000;
    const rows=sh.getLastRow()>1?sh.getRange(2,1,sh.getLastRow()-1,2).getValues():[];
    const used=new Set(rows.filter(r=>Number(r[1])>cutoff).map(r=>String(r[0])));
    const c=d.candidates.find(c=>c.keys.every(k=>!used.has(k)));
    if (!c) return out({ok:false,error:'انتهت الأسئلة المتاحة لهذا الأسبوع'});
    sh.getRange(sh.getLastRow()+1,1,c.keys.length,2).setValues(c.keys.map(k=>[k,now]));
    SpreadsheetApp.flush();
    return out({ok:true,id:c.id});
  } catch (_) { return out({ok:false,error:'تعذر حفظ سجل الأسئلة'}); }
  finally { if(lock.hasLock()) lock.releaseLock(); }
}
