// Local protocol test with mocked Apps Script services and real doPost source.
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
let now=Date.now(),rows=[['Key','Used UTC milliseconds'],['past',now-604800001],['recent',now-1000]],locked=false;
const sheet={getLastRow:()=>rows.length,appendRow:r=>rows.push(r),getRange:(row,col,len)=>({getValues:()=>rows.slice(row-1,row-1+len),setValues:v=>rows.splice(row-1,0,...v)})};
const context=vm.createContext({
 ContentService:{MimeType:{JSON:'json'},createTextOutput:s=>({setMimeType:()=>s})},
 PropertiesService:{getScriptProperties:()=>({getProperty:k=>k==='GAME_SECRET'?'test-secret':'test-sheet'})},
 LockService:{getScriptLock:()=>({waitLock:()=>{assert.equal(locked,false);locked=true},hasLock:()=>locked,releaseLock:()=>{locked=false}})},
 SpreadsheetApp:{openById:()=>({getSheetByName:()=>sheet}),flush:()=>{}},
 Date:{now:()=>now},
});
vm.runInContext(fs.readFileSync('GoogleAppsScript.gs','utf8'),context);
const call=(d)=>JSON.parse(context.doPost({postData:{contents:JSON.stringify({secret:'test-secret',...d})}}));
const before=rows.length;
assert.deepEqual(call({protocol:2,op:'availability',keys:['past','recent','none']}),{protocol:2,ok:true,used:{past:now-604800001,recent:now-1000}});
assert.equal(rows.length,before);
assert.equal(call({protocol:2,op:'availability',keys:['past'],secret:'wrong'}).ok,false);
const c=(id,key)=>({id,keys:[key]});
assert.equal(call({protocol:2,op:'reserve',candidates:[c(1,'past'),c(2,'never')]}).id,2);
assert.equal(call({protocol:2,op:'reserve',candidates:[c(1,'past'),c(2,'never')]}).id,1);
assert.equal(call({protocol:2,op:'reserve',candidates:[c(1,'past'),c(2,'recent')]}).code,'exhausted');
assert.equal(call({protocol:2,op:'reserve',allowOld:true,candidates:[c(1,'past'),c(2,'recent')]}).id,2);
assert.equal(call({candidates:[c(3,'legacy-new')]}).id,3);
assert.equal(call({candidates:[c(3,'legacy-new')]}).ok,false);
assert.equal(rows.length,before+4);assert.equal(locked,false);
console.log('PASS: Apps Script availability, 7 days, explicit reuse, oldest, no deletion, authentication, legacy reserve');
