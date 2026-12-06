// Runs inside the page. All arguments are serialized as JSON by the main process.
function inspectPage({mode,params,selected,path}) {
  const state = value => ({state:value});
  const wait = state('page_not_ready');
  const text = e => e?.innerText.trim() || '';
  const lines = e => text(e).split('\n').map(x=>x.trim()).filter(Boolean);
  const all = (e,q) => [...e.querySelectorAll(q)];
  const visible = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  if(location.origin!=='https://www.zhipin.com') return state('redirect');
  if(location.pathname.startsWith('/web/user/')) return state('login_required');
  if(location.pathname!==path) return state('unexpected_page');
  if(/环境异常|安全验证|请完成验证|访问受限/.test(document.title) ||
     /^.{0,60}(环境异常|请完成验证|访问受限)/.test(text(document.body).slice(0,100))) return state('verification_required');

  if(mode==='jobs') {
    const cards=all(document,'.job-card-box');
    if(!cards.length) return wait;
    const jobs=cards.slice(0,params.limit??15).flatMap(card=>{
      const a=card.querySelector('a.job-name');
      return a ? [{title:text(a),company:text(card.querySelector('a[href*="/gongsi/"]')),url:a.origin+a.pathname,visible_text:lines(card)}] : [];
    });
    return {state:'ready',jobs};
  }
  if(mode==='detail'||mode==='greet') {
    const banner=document.querySelector('.job-banner');
    const title=text(banner?.querySelector('h1'));
    const company=document.querySelector('.sider-company');
    if(!title || !company) return wait;
    if(mode==='detail') {
      const sections=[banner,company,document.querySelector('.job-detail'),document.querySelector('.location-address')];
      return {state:'ready',result:sections.map(text).filter(Boolean).join('\n').slice(0,10000)};
    }
    if(title!==params.position || !all(company,'a').some(a=>text(a)===params.company))
      return state('job_company_or_position_mismatch');
    const buttons=all(banner,'.btn-startchat').filter(e=>visible(e)&&text(e)==='立即沟通');
    if(buttons.length!==1) return state('first_contact_unavailable');
    buttons[0].click();
    return {state:'ready',submitted:true,result:'已点击首次沟通，请核对会话送达状态'};
  }
  const rows=all(document,'.friend-content');
  if(!rows.length) return wait;
  const fields=row=>{
    const get=q=>text(row.querySelector(q));
    const identity=all(row,'.name-box span').filter(e=>!e.querySelector('span')).map(text);
    return [get('.time'),...identity,get('.message-status'),get('.last-msg-text')];
  };
  if(mode==='inbox') {
    const previews=rows.map(fields);
    if(previews.some(r=>r.length!==6||!r[1]||!r[2])) return state('unexpected_inbox_format');
    return {state:'ready',conversation_count:rows.length,previews};
  }
  if(!selected) {
    const name=params.contact||params.keyword;
    const matches=rows.filter(row=>{
      const r=fields(row);
      return name ? r[1]===name && (!params.company||r[2]===params.company) : !!row.querySelector('.message-status.status-delivery');
    });
    if(!matches.length || (name && matches.length!==1)) return state('no_unique_conversation');
    const identity=fields(matches[0]).slice(1,3);
    matches[0].click();
    return {state:'opening',identity};
  }
  const panel=document.querySelector('.chat-conversation');
  if(!panel) return wait;
  const heading=lines(panel.querySelector('.user-info'));
  if(heading[0]!==selected[0] || heading[1]!==selected[1]) return wait;
  const position=lines(panel.querySelector('.left-content'));
  const messages=all(panel,'.message-item').map(e=>({
    kind:e.querySelector('.message-card-wrap')?'card':e.classList.contains('item-myself')?'outgoing':'incoming',
    visible_text:lines(e)
  }));
  if(mode==='history') {
    if(!messages.length) return wait;
    return {state:'ready',contact:selected[0],company:selected[1],messages:messages.filter(m=>m.kind!=='card').map(m=>({direction:m.kind,text:m.visible_text.join('\n')}))};
  }
  if(mode==='conversation') {
    if(!position.length) return wait;
    return {state:'ready',conversation:{contact:selected,position,messages}};
  }
  if(position[0]!==params.position) return state('position_mismatch');
  const field=panel.querySelector('.chat-input');
  if(!field?.isContentEditable) return wait;
  const draft=()=>field.innerText.replace(/\r\n/g,'\n').replace(/^\n$/,'');
  const update=value=>{
    field.innerText=value;
    field.dispatchEvent(new Event('input',{bubbles:true}));
  };
  // Rehydrate only a matching staged draft into an empty editor for this recipient.
  if(!draft() && params.staged) {
    if(params.staged!==params.expected) return state('draft_changed');
    update(params.staged);
  }
  if(draft()!==params.expected) return state('draft_changed');
  if(mode==='draft') {
    update(params.text);
    if(draft()!==params.text) return state('draft_changed');
    return {state:'ready',result:'已更新草稿'};
  }
  if(mode!=='send' || !params.text.trim()) return state('invalid_operation');
  const buttons=all(panel,'.btn-send').filter(e=>visible(e)&&!e.disabled&&!e.classList.contains('disabled'));
  if(buttons.length!==1) return state('send_unavailable');
  buttons[0].click();
  return {state:'ready',submitted:true,result:'已点击发送，请核对会话送达状态'};
}
module.exports={inspectPage};
