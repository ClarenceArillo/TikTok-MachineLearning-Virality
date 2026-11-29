/* DOM contract checks, not a substitute for visual browser QA.
 * npm install --prefix <temporary-dir> --no-save --no-package-lock --ignore-scripts jsdom
 * node scripts/verify_commerce_ui.cjs <temporary-dir>/node_modules
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {JSDOM} = process.argv[2] ? require(path.resolve(process.argv[2], 'jsdom')) : require('jsdom');
const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'src/strategy_library.json'), 'utf8');
const pack = {...JSON.parse(source), freshness: 'reviewed', market: 'PH', live_trends: false};
const registry = JSON.parse(fs.readFileSync(path.join(root, 'src/commerce_datasets.json'), 'utf8'));
const model = JSON.parse(fs.readFileSync(path.join(root, 'outputs/run/report.json'), 'utf8'));
const dom = new JSDOM(fs.readFileSync(path.join(root, 'web/index.html'), 'utf8'), {url: 'http://localhost/', runScripts: 'outside-only', pretendToBeVisual: true});
const window = dom.window;
window.matchMedia = () => ({matches:false});
window.scrollTo = () => {};
window.HTMLElement.prototype.scrollIntoView = () => {};
const calls = [];
const report = {mode:'published', headline:'Investigate the shopping step', summary:'A measured test.', metrics:[], strengths:[], priorities:[], next_test:{change:'Test one CTA',watch:'Product click rate'}, commerce_decision:{goal_label:'Affiliate earnings',market:'PH',primary_metric:'Product click rate',unknowns:[],measurement_notes:[]}, strategy_basis:pack};
const forecast = {historical_probability:.05, threshold:.1, target:'Historical reach', statistics:{
  training_baseline:.05, selection_quantiles:{p50:.04, p90:.08}, holdout_reliability:model.test_reliability,
  holdout_metrics:model.test_metrics, evaluation_scope:model.evaluation_status,
}};
const growth = {points:[{age_days:.5,views:200},{age_days:1,views:500}], elapsed_days:.5, view_change:300, relative_change:1.5, views_per_day:600};
window.fetch = async (url, options={}) => {
  calls.push({url, options});
  let result;
  if (url === '/api/model') result = model;
  else if (url === '/api/session') result = {authenticated:false,provider:null,auth_required:false};
  else if (url.startsWith('/api/trends?market=')) result = {market:url.split('=').at(-1), status:'fresh',
    feeds:[{source:'Google Trends RSS',status:'fresh',fetched_at:'2026-11-27T08:00:00Z'}],
    topics:[{id:'google-0123456789abcdef',status:'fresh',source:'Google Trends RSS',signal:'search_interest',title:'Lunch recipes',search_volume:'100+',published_at:'2026-11-27T07:00:00Z',url:'https://trends.google.com/trends/explore?geo=PH&q=lunch'}]};
  else if (url === '/api/capabilities') result = {gemini_configured:false,max_upload_bytes:52428800};
  else if (url.startsWith('/api/strategies')) result = pack;
  else if (url === '/api/commerce-data') result = registry;
  else if (url === '/api/commerce-report') result = {creator_report:report,provider_called:false};
  else if (url === '/api/benchmark') result = {creator_report:{...report, statistics:{growth, retention:{completion_rate:.3}}}};
  else if (url === '/api/predict') result = forecast;
  else if (url === '/api/inspect-link') result = {status:'needs_snapshot',inspection:{title:'',author:null,source:'user_supplied_link',url:'https://www.tiktok.com/@demo/video/1234567890',counts:{views:null,likes:null,comments:null,shares:null,saves:null},warnings:[],observed_at:new Date().toISOString()},snapshot_source:'user_supplied_link',comparison:null,creator_report:report,ai_interpretation:{status:'not_requested'}};
  else if (url === '/api/video') result = {creator_report:{...report,mode:'draft'},media:{duration:20,width:720,height:1280,orientation:'portrait',has_audio:true},creative_review:{status:'not_requested'},local_checks:[]};
  else throw new Error(`Unexpected network request: ${url}`);
  return {ok:true,json:async()=>result};
};
const flush = async () => {for(let i=0;i<5;i++) await new Promise(resolve=>setImmediate(resolve));};
const set = (form,name,value) => {form.elements[name].value=value; form.elements[name].dispatchEvent(new window.Event('input',{bubbles:true}));};

(async()=>{
  window.eval(['web/analytics.js', 'web/app.js'].map(file => fs.readFileSync(path.join(root,file),'utf8')).join('\n'));
  await flush();
  assert.equal(window.document.querySelectorAll('.commerce-brief').length,3);
  assert(calls.every(call=>!call.options.method), 'Page load must perform no provider/analysis submission');
  window.document.querySelector('[data-tab=trends]').click();
  assert(!window.document.querySelector('#tab-trends').classList.contains('hidden'));
  assert.equal(window.document.querySelectorAll('.trend-card').length,1);
  const trendFilter=window.document.querySelector('#trend-filter');
  trendFilter.value='no match'; trendFilter.dispatchEvent(new window.Event('input'));
  assert.equal(window.document.querySelectorAll('.trend-card').length,0);
  trendFilter.value=''; trendFilter.dispatchEvent(new window.Event('input'));
  window.document.querySelector('.trend-use').click();
  assert.equal(window.document.querySelector('#video-form').elements.caption.value,'Lunch recipes');
  assert.equal(window.document.querySelector('#draft-trend-id').value,'google-0123456789abcdef');
  assert(!window.document.querySelector('#tab-video').classList.contains('hidden'));
  for (const formId of ['video','link','benchmark']) {
    const form = window.document.getElementById(`${formId}-form`);
    assert.equal(form.querySelector('[name=goal]').options.length,7);
    assert.equal(form.querySelector('.commerce-brief').disabled,true);
    assert.equal(new window.FormData(form).has('commerce_product_name'),false);
  }
  const form=window.document.getElementById('benchmark-form');
  set(form,'goal','affiliate'); form.elements.goal.dispatchEvent(new window.Event('change',{bubbles:true}));
  set(form,'commerce_product_name','Lunch bag'); set(form,'commerce_benefit','Fits the demonstrated containers');
  set(form,'shop_product_impressions','2000');set(form,'shop_product_clicks','60');set(form,'shop_orders','0');
  assert.equal(form.elements.views.required,false);
  assert.equal(form.elements.age_days.required,false);
  assert.equal(form.checkValidity(),true,'A commerce report does not require views, video age or URL');
  form.dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true}));await flush();
  const commerceCall=calls.find(call=>call.url==='/api/commerce-report');
  const payload=JSON.parse(commerceCall.options.body);
  assert.equal(payload.commerce.market,'PH'); assert.equal(payload.commerce.language,'Taglish');
  assert.equal(payload.commerce_snapshot.orders,0); assert.equal(payload.commerce_snapshot.gross_revenue,null);
  assert.equal(payload.video_views,null); assert.equal(payload.include_gemini,undefined);
  assert(window.document.querySelector('#benchmark-result .commerce-decision'));
  set(form,'goal','reach');form.elements.goal.dispatchEvent(new window.Event('change',{bubbles:true}));
  assert.equal(form.querySelector('.commerce-brief').disabled,true);
  assert.equal(form.elements.views.required,true);
  assert.equal(new window.FormData(form).has('shop_orders'),false);
  set(form,'views','500'); set(form,'age_days','1'); set(form,'watch_completion','30');
  [...form.querySelectorAll('button')].find(button => button.textContent === 'Add earlier reading').click();
  set(form,'prior_age','.5'); set(form,'prior_views','200');
  assert.equal(form.checkValidity(), true);
  form.dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true})); await flush();
  const growthCall = calls.find(call => call.url === '/api/benchmark');
  assert.deepEqual(JSON.parse(growthCall.options.body).prior_snapshots, [{age_days:.5,views:200}]);
  assert.equal(JSON.parse(growthCall.options.body).watch.completion_rate,.3);
  assert(window.document.querySelector('#benchmark-result .analytics-chart'));
  const predict = window.document.querySelector('#predict-form');
  predict.dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true})); await flush();
  assert.equal(window.document.querySelectorAll('#predict-result meter').length,3);
  const video=window.document.getElementById('video-form');
  set(video,'goal','seller');video.elements.goal.dispatchEvent(new window.Event('change',{bubbles:true}));
  set(video,'commerce_product_name','Lunch bag');set(video,'commerce_benefit','Fits two containers');
  video.dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true}));await flush();
  const videoCall=calls.find(call=>call.url==='/api/video');
  const brief=JSON.parse(videoCall.options.body.get('context'));
  assert.equal(brief.goal,'seller');assert.equal(brief.commerce.product_name,'Lunch bag');
  assert.equal(brief.trend_id,'google-0123456789abcdef');
  assert.equal(videoCall.options.body.get('include_gemini'),'false');
  const consent=window.document.getElementById('video-gemini');
  assert.equal(consent.disabled,false,'Consent remains operable when Gemini is not configured');
  consent.click();
  assert.equal(consent.checked,true,'The labeled consent checkbox toggles on');
  video.dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true}));await flush();
  const consentedVideo=calls.filter(call=>call.url==='/api/video').at(-1);
  assert.equal(consentedVideo.options.body.get('include_gemini'),'true');
  assert.equal(consentedVideo.options.body.get('consent'),'true');
  consent.click();
  assert.equal(consent.checked,false,'The consent checkbox can be withdrawn before submission');
  const link=window.document.getElementById('link-form');
  const linkConsent=window.document.getElementById('link-gemini');
  assert.equal(linkConsent.disabled,false,'Published-post consent remains available when Gemini is not configured');
  set(link,'url','https://www.tiktok.com/@demo/video/1234567890');
  linkConsent.click();
  assert.equal(new window.FormData(link).get('gemini'),'on','The published-post checkbox toggles on');
  link.dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true}));await flush();
  const consentedLink=calls.filter(call=>call.url==='/api/inspect-link').at(-1);
  assert.equal(JSON.parse(consentedLink.options.body).include_gemini,true);
  assert.equal(JSON.parse(consentedLink.options.body).consent,true);
  linkConsent.click();
  assert.equal(new window.FormData(link).get('gemini'),null,'Consent can be turned back off');
  console.log('PASS: trend selection, forecast bars, snapshot growth and watch data, commerce goals, consent controls, and zero automatic AI submissions.');
  window.close();
})().catch(error=>{console.error(error);process.exitCode=1;window.close();});
