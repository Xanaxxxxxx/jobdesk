// Serialized into an isolated renderer. Read only public listing metadata.
function inspectListing({url, platform}) {
  const expected = new URL(url);
  const visibleText = document.body?.innerText || '';
  const top = visibleText.slice(0, 1000);
  const result = {state:'unknown', title:'', published_on:null};
  if (/安全验证|请完成验证|环境异常/.test(document.title + top)) return {...result,state:'verification_required'};
  if (/\/(?:login|web\/user)(?:\/|$)/.test(location.pathname)) return {...result,state:'login_required'};
  if (location.origin !== expected.origin || location.pathname !== expected.pathname) return result;
  if (/该职位已下线|该职位已关闭|职位已结束|该职位已停止招聘|该职位已过期/.test(top)) return {...result,state:'closed'};
  const visible = el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden';
  const labels = platform === 'boss' ? ['立即沟通','继续沟通'] : ['投递','投递简历','已投递'];
  const controls = [...document.querySelectorAll('button, [role="button"], .btn-startchat')].filter(visible);
  const active = controls.some(el => labels.includes(el.innerText.trim()) && !el.disabled && el.getAttribute('aria-disabled') !== 'true');
  const submitted = platform === 'feishu' && controls.some(el => el.innerText.trim() === '已投递');
  const title = platform === 'boss' ? document.querySelector('.job-banner h1')?.innerText.trim() : document.title.split(' - ')[0].trim();
  if (!title || !visibleText.includes(title)) return result;
  const displayDate = visibleText.match(/(?:发布时间|发布日期|发布于)\s*[:：]?\s*(\d{4}[-./年]\d{1,2}[-./月]\d{1,2})/);
  const dateSuffix = visibleText.match(/(\d{4}[-./年]\d{1,2}[-./月]\d{1,2})日?\s*发布(?:\s|$)/);
  let published = displayDate?.[1] || dateSuffix?.[1];
  for (const tag of document.querySelectorAll('script[type="application/ld+json"]')) {
    try {
      const obj = JSON.parse(tag.textContent);
      const items = Array.isArray(obj) ? obj : (obj['@graph'] || [obj]);
      const job = items.find(x => x['@type'] === 'JobPosting' && (!x.title || x.title === title));
      if (job?.datePosted) published = String(job.datePosted).slice(0,10);
    } catch {}
  }
  const parts = published?.match(/^(\d{4})[-./年](\d{1,2})[-./月](\d{1,2})$/);
  return {title, state:submitted?'already_applied':active?'open':'unknown',
    published_on:parts ? [parts[1],parts[2].padStart(2,'0'),parts[3].padStart(2,'0')].join('-') : null};
}
module.exports = {inspectListing};
