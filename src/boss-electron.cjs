const {app, BrowserWindow, session} = require('electron');
const path = require('node:path');
const fs = require('node:fs');
const {setTimeout: delay} = require('node:timers/promises');

const profile = path.join(process.env.BOSS_DATA_DIR || path.join(require('node:os').homedir(), 'Library', 'Application Support', 'boss-zhipin-mcp'), 'electron-profile');
fs.mkdirSync(profile, {recursive:true, mode:0o700});
app.setPath('userData', profile);
const [mode, keyword = ''] = process.argv.slice(2);
const login = mode === 'login';
if (!login && process.platform === 'darwin') app.setActivationPolicy('prohibited');
const origin = 'https://www.zhipin.com';
async function run() {
  const ses = session.fromPartition('persist:boss');
  ses.setPermissionRequestHandler((_contents, _permission, cb) => cb(false));
  const win = new BrowserWindow({show:login, focusable:login, width:1160, height:800,
    webPreferences:{session:ses, sandbox:true, contextIsolation:true, nodeIntegration:false, backgroundThrottling:false}});
  win.webContents.setWindowOpenHandler(() => ({action:'deny'}));
  let shown = win.isVisible(), focused = win.isFocused();
  win.on('show', () => { shown=true; });
  win.on('focus', () => { focused=true; });
  const url = new URL(login ? '/web/user/' : ['inbox','history'].includes(mode) ? '/web/geek/chat' : '/web/geek/jobs', origin);
  if (mode === 'jobs') {
    url.searchParams.set('city','101280600');
    url.searchParams.set('jobType','1902');
    if (keyword) url.searchParams.set('query',keyword);
  }
  await win.loadURL(url.href);
  if (login) return;
  let selected = false;
  const deadline = Date.now()+14000;
  let result;
  while (Date.now()<deadline) {
    result = await win.webContents.executeJavaScript(`(() => {
      if (location.origin !== 'https://www.zhipin.com') return {state:'redirect'};
      if (/环境异常|安全验证|请完成验证|访问受限/.test(document.body.innerText)) return {state:'verification_required'};
      if (location.pathname.startsWith('/web/user/')) return {state:'login_required'};
      if (location.pathname === '/web/geek/chat') {
        const rows = [...document.querySelectorAll('.friend-content')];
        const fields = row => {
          const get = selector => row.querySelector(selector)?.innerText.trim() || '';
          const identity = [...row.querySelectorAll('.name-box span')].filter(e=>!e.querySelector('span')).map(e=>e.innerText.trim());
          return [get('.time'), ...identity, get('.message-status'), get('.last-msg-text')];
        };
        if (rows.length && ${JSON.stringify(mode)} === 'inbox') {
          const previews=rows.map(fields);
          if (previews.some(r=>r.length!==6 || !r[1] || !r[2])) return {state:'unexpected_inbox_format'};
          return {state:'ready',conversation_count:rows.length,previews};
        }
        if (rows.length && ${JSON.stringify(mode)} === 'history') {
          const name=${JSON.stringify(keyword)};
          const matches=rows.filter(row=>name ? fields(row)[1]===name : !!row.querySelector('.message-status.status-delivery'));
          if(!matches.length || (name && matches.length!==1)) return {state:'no_unique_conversation'};
          const target=fields(matches[0]);
          if (!${selected}) { matches[0].click(); return {state:'opening'}; }
          const panel=document.querySelector('.chat-conversation');
          const heading=panel?.querySelector('.user-info')?.innerText || '';
          const messages=[...(panel?.querySelectorAll('.message-item')||[])].filter(e=>!e.querySelector('.message-card-wrap'))
            .map(e=>({direction:e.classList.contains('item-myself')?'outgoing':'incoming',text:e.innerText.trim()})).filter(m=>m.text);
          if(heading.includes(target[1]) && heading.includes(target[2]) && messages.length)
            return {state:'ready',contact:target[1],company:target[2],messages};
        }
      }
      if (location.pathname === '/web/geek/jobs') {
        const jobs=Array.from(document.querySelectorAll('.job-card-box')).slice(0,15).map(card=>{
          const a=card.querySelector('a.job-name');
          if(!a) return null;
          return {title:a.innerText,company:card.querySelector('a[href*="/gongsi/"]')?.innerText,url:a.origin+a.pathname};
        }).filter(Boolean);
        if(jobs.length) return {state:'ready',jobs};
      }
      return {state:'page_not_ready'};
    })()`);
    if(result.state === 'opening') selected = true;
    else if(result.state !== 'page_not_ready') break;
    await delay(500);
  }
  console.log(JSON.stringify({...result,pathname:new URL(win.webContents.getURL()).pathname,window_shown:shown,window_focused:focused}));
  win.destroy();
}
app.whenReady().then(run).catch(()=>{console.log(JSON.stringify({state:'load_failed'}));app.exit(1);});
app.on('window-all-closed',()=>app.quit());
