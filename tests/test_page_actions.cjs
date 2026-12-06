const test = require('node:test');
const assert = require('node:assert/strict');
const {inspectPage} = require('../src/page-actions.cjs');

test('draft editing and one send in a simulated conversation', () => {
  const field = {innerText:'', isContentEditable:true, dispatchEvent() {}};
  let clicks=0;
  const button = {getClientRects:()=>[{}],classList:{contains:()=>false},click(){clicks++;}};
  const panel = {
    querySelector:q=>({'.user-info':{innerText:'Contact\nCompany'},'.left-content':{innerText:'Role'},'.chat-input':field}[q]),
    querySelectorAll:q=>q==='.btn-send'?[button]:[],
  };
  global.document={title:'',body:{innerText:''},querySelector:()=>panel,querySelectorAll:()=>[{}]};
  global.location={origin:'https://www.zhipin.com',pathname:'/web/geek/chat'};
  global.getComputedStyle=()=>({visibility:'visible'});
  const call=(mode,params)=>inspectPage({mode,params:{position:'Role',...params},selected:['Contact','Company'],path:location.pathname});
  assert.equal(call('draft',{expected:'',text:'hello'}).state,'ready');
  assert.equal(field.innerText,'hello');
  field.innerText='conflicting draft';
  assert.equal(call('send',{expected:'hello',text:'hello',staged:'hello'}).state,'draft_changed');
  field.innerText='';
  assert.equal(call('send',{expected:'hello',text:'hello',staged:'hello',position:'Other'}).state,'position_mismatch');
  assert.equal(clicks,0);
  assert.equal(call('send',{expected:'hello',text:'hello',staged:'hello'}).submitted,true);
  assert.equal(clicks,1);
});
