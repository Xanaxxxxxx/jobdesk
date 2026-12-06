const {app, BrowserWindow, session} = require('electron');
const path = require('node:path');
const fs = require('node:fs');
const {setTimeout: delay} = require('node:timers/promises');
const {inspectListing} = require('./listing_status.cjs');
const {inspectPage} = require('./page-actions.cjs');

const directory = process.env.BOSS_DATA_DIR || path.join(require('node:os').homedir(), 'Library', 'Application Support', 'boss-zhipin-mcp');
const profile = path.join(directory, 'electron-profile');
fs.mkdirSync(profile, {recursive:true, mode:0o700});
app.setPath('userData', profile);
const mode = process.argv[2];
const login = mode === 'login';
if (!login && process.platform === 'darwin') app.setActivationPolicy('prohibited');
const origin = 'https://www.zhipin.com';

async function run() {
  const params = login ? {} : JSON.parse(fs.readFileSync(0, 'utf8') || '{}');
  const ses = session.fromPartition(mode==='listing_status' && params.platform==='feishu' ? 'jobdesk-public-feishu' : 'persist:boss');
  ses.setPermissionRequestHandler((_contents, _permission, cb) => cb(false));
  const win = new BrowserWindow({show:login, focusable:login, width:1160, height:800,
    webPreferences:{session:ses, sandbox:true, contextIsolation:true, nodeIntegration:false, backgroundThrottling:false}});
  win.webContents.setWindowOpenHandler(() => ({action:'deny'}));
  let shown = win.isVisible(), focused = win.isFocused();
  win.on('show', () => { shown=true; });
  win.on('focus', () => { focused=true; });
  const url = new URL('/web/geek/chat', origin);
  if (login) url.pathname='/web/user/';
  if (mode==='jobs') {
    url.pathname='/web/geek/jobs';
    url.searchParams.set('city',params.city || '101280600');
    if(params.internship!==false) url.searchParams.set('jobType','1902');
    if(params.keyword) url.searchParams.set('query',params.keyword);
  }
  if (['detail','greet'].includes(mode)) {
    if (!/^[\w~-]+$/.test(params.job_id)) throw new Error('invalid job');
    url.pathname='/job_detail/'+params.job_id+'.html';
  }
  if (mode==='listing_status') {
    const listing = new URL(params.url);
    const boss = listing.origin===origin && /^\/job_detail\/[\w~-]+\.html$/.test(listing.pathname);
    const feishu = listing.protocol==='https:' && /^[a-z0-9-]+\.jobs\.feishu\.cn$/.test(listing.host) && /^\/[^/]+\/position\/\d+\/detail$/.test(listing.pathname);
    if (!(boss || feishu) || listing.username || listing.password) throw Error('invalid listing');
    await win.loadURL(listing.href);
    const args=JSON.stringify({url:listing.href,platform:boss?'boss':'feishu'});
    const deadline=Date.now()+12000;
    let result;
    do {
      result=await win.webContents.executeJavaScript('('+inspectListing.toString()+')('+args+')');
      if(result.state!=='unknown') break;
      await delay(350);
    } while(Date.now()<deadline);
    console.log(JSON.stringify({...result, window_shown:shown, window_focused:focused}));
    win.destroy();
    return;
  }
  await win.loadURL(url.href);
  if (login) return;
  let selected = null;
  const deadline = Date.now()+16000;
  let result = {state:'page_not_ready'};
  while (Date.now()<deadline) {
    const args = JSON.stringify({mode,params,selected,path:url.pathname});
    result = await win.webContents.executeJavaScript('('+inspectPage.toString()+')('+args+')');
    if(result.state==='opening') selected=result.identity;
    else if(result.state!=='page_not_ready') break;
    await delay(300);
  }
  // Give a single submitted UI action time to reach the site before closing.
  if(result.submitted) await delay(2500);
  else if(mode==='draft' && result.state==='ready') await delay(500);
  console.log(JSON.stringify({...result,pathname:new URL(win.webContents.getURL()).pathname,window_shown:shown,window_focused:focused}));
  win.destroy();
}
app.whenReady().then(run).catch(()=>{console.log(JSON.stringify({state:'load_failed'}));app.exit(1);});
app.on('window-all-closed',()=>app.quit());
