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
window.fetch = async (url, options={}) => {
  calls.push({url, options});
  let result;
  if (url === '/api/model') result = model;
  else if (url === '/api/capabilities') result = {gemini_configured:false,max_upload_bytes:52428800};
  else if (url.startsWith('/api/strategies')) result = pack;
  else if (url === '/api/commerce-data') result = registry;
  else if (url === '/api/commerce-report' || url === '/api/benchmark') result = {creator_report:report,provider_called:false};
  else if (url === '/api/video') result = {creator_report:{...report,mode:'draft'},media:{duration:20,width:720,height:1280,orientation:'portrait',has_audio:true},creative_review:{status:'not_requested'},local_checks:[]};
  else throw new Error(`Unexpected network request: ${url}`);
  return {ok:true,json:async()=>result};
};
const flush = async () => {for(let i=0;i<5;i++) await new Promise(resolve=>setImmediate(resolve));};
const set = (form,name,value) => {form.elements[name].value=value; form.elements[name].dispatchEvent(new window.Event('input',{bubbles:true}));};

(async()=>{
  window.eval(fs.readFileSync(path.join(root,'web/app.js'),'utf8'));
  await flush();
  assert.equal(window.document.querySelectorAll('.commerce-brief').length,3);
  assert(calls.every(call=>!call.options.method), 'Page load must perform no provider/analysis submission');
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
  const video=window.document.getElementById('video-form');
  set(video,'goal','seller');video.elements.goal.dispatchEvent(new window.Event('change',{bubbles:true}));
  set(video,'commerce_product_name','Lunch bag');set(video,'commerce_benefit','Fits two containers');
  video.dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true}));await flush();
  const videoCall=calls.find(call=>call.url==='/api/video');
  const brief=JSON.parse(videoCall.options.body.get('context'));
  assert.equal(brief.goal,'seller');assert.equal(brief.commerce.product_name,'Lunch bag');
  assert.equal(videoCall.options.body.get('include_gemini'),'false');
  assert(window.document.querySelector('#evidence-content .dataset-reference'));
  console.log('PASS: initial page load, seven goals, conditional fields, manual commerce payload, missing/zero semantics, draft context, research references, and no automatic AI calls.');
  window.close();
})().catch(error=>{console.error(error);process.exitCode=1;window.close();});
