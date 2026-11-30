import json, uuid
def nid(): return str(uuid.uuid4())
nodes=[]; conns={}
def add(name,type_,tv,params,pos,creds=None,extra=None):
    n={"id":nid(),"name":name,"type":type_,"typeVersion":tv,"position":pos,"parameters":params}
    if creds:n["credentials"]=creds
    if extra:n.update(extra)
    nodes.append(n); return name
def link(a,b,out=0):
    conns.setdefault(a,{"main":[]})
    while len(conns[a]["main"])<=out: conns[a]["main"].append([])
    conns[a]["main"][out].append({"node":b,"type":"main","index":0})
def code(name,js,pos): return add(name,"n8n-nodes-base.code",2,{"jsCode":js},pos)
GB='const S=(t,p,i)=>({type:t,properties:p,items:i});const STR={type:"STRING"};const gb=(p,sc)=>({contents:[{parts:[{text:p}]}],generationConfig:{temperature:0,maxOutputTokens:32000,responseMimeType:"application/json",responseSchema:sc}});\n'
GBT='const gb=(p,sc)=>({contents:[{parts:[{text:p}]}],generationConfig:{temperature:0.3,maxOutputTokens:4000,responseMimeType:"application/json",responseSchema:sc}});\n'
PARSE='const pj=(it)=>JSON.parse(it.json.candidates[0].content.parts[0].text);\n'
def gem(name,pos):
    return add(name,"n8n-nodes-base.httpRequest",4.2,{
      "method":"POST","url":"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
      "authentication":"genericCredentialType","genericAuthType":"httpQueryAuth",
      "sendBody":True,"specifyBody":"json","jsonBody":"={{ JSON.stringify($json.body) }}",
      "options":{"timeout":170000}},pos,extra={"retryOnFail":True,"maxTries":3,"waitBetweenTries":5000})

x=0
def P(): 
    global x; x+=240; return [x,300]
t=add("Upload reviews CSV","n8n-nodes-base.formTrigger",2.2,{
 "formTitle":"Groww Review Pulse","formDescription":"Upload the public reviews CSV (columns: review_id, date, rating, review_text). The workflow analyses it, then asks you to approve before anything is saved or drafted.",
 "formFields":{"values":[{"fieldLabel":"data","fieldType":"file","multipleFiles":False,"acceptFileTypes":".csv","requiredField":True}]},
 "options":{}},[0,300],extra={"webhookId":nid()})
e=add("Read CSV","n8n-nodes-base.extractFromFile",1,{"operation":"csv","binaryPropertyName":"data","options":{}},P()); link(t,e)
a=code("Build review list",r'''const rows=$input.all().map(i=>i.json);
const revs=rows.filter(r=>r.review_id&&r.review_text).map(r=>({id:String(r.review_id).slice(0,8),rating:Number(r.rating),text:String(r.review_text),date:String(r.date)}));
const dates=revs.map(r=>r.date).sort();
return [{json:{revs,n:revs.length,from:dates[0],to:dates[dates.length-1]}}];''',P()); link(e,a)
b=code("Prep: define themes",GB+r'''const d=$input.first().json;
const slim=d.revs.map(r=>({id:r.id,rating:r.rating,text:r.text}));
const p='You are a product analyst for Groww (Indian investing app). Read these Play Store reviews (JSON: id, rating, text).\nDefine AT MOST 5 distinct themes that cover most reviews. Return ONLY JSON: {"themes":[{"name":str,"summary":str}]}.\nREVIEWS:\n'+JSON.stringify(slim);
return [{json:{body:gb(p,{type:"OBJECT",properties:{themes:{type:"ARRAY",items:{type:"OBJECT",properties:{name:{type:"STRING"},summary:{type:"STRING"}},required:["name","summary"]}}},required:["themes"]})}}];''',P()); link(a,b)
g1=gem("Gemini: define themes",P()); link(b,g1)
c=code("Prep: assign batches",GB+PARSE+r'''const themes=pj($input.first()).themes.slice(0,5);
const revs=$('Build review list').first().json.revs.map(r=>({id:r.id,rating:r.rating,text:r.text}));
const names=themes.map((t,i)=>[i,t.name]);
const out=[];
for(let b=0;b<revs.length;b+=250){
 const chunk=revs.slice(b,b+250);
 const p='Assign each review to the single best theme, or -1 if none fit.\nTHEMES: '+JSON.stringify(names)+'\nReturn ONLY JSON: {"assignments":[{"id":str,"theme":int}]} with one entry per review.\nREVIEWS:\n'+JSON.stringify(chunk);
 out.push({json:{themes,body:gb(p,{type:"OBJECT",properties:{assignments:{type:"ARRAY",items:{type:"OBJECT",properties:{id:{type:"STRING"},theme:{type:"INTEGER"}},required:["id","theme"]}}},required:["assignments"]})}});
}
return out;''',P()); link(g1,c)
g2=gem("Gemini: assign reviews (per batch)",P()); link(c,g2)
d=code("Count, rank, prep quotes",GB+PARSE+r'''const all=$('Build review list').first().json;
const by={},rate={}; all.revs.forEach(r=>{by[r.id]=r.text;rate[r.id]=r.rating;});
const themes=$('Prep: assign batches').first().json.themes;
const assign={};
for(const it of $input.all()){ for(const a of pj(it).assignments){ if(by[a.id]!==undefined&&Number.isInteger(a.theme)) assign[a.id]=a.theme; } }
themes.forEach((t,i)=>{
 const ids=Object.keys(assign).filter(k=>assign[k]===i);
 t.review_count=ids.length;
 t.avg_rating=ids.length?Math.round(100*ids.reduce((s,k)=>s+rate[k],0)/ids.length)/100:null;
 t.share_pct=Math.round(1000*ids.length/all.n)/10;
 t.low_rated_count=ids.filter(k=>rate[k]<=3).length;
 t._ids=ids;
});
const prob=themes.filter(t=>t.avg_rating!==null&&t.avg_rating<3.5);
const pool=prob.length>=3?prob:themes;
const top=[...pool].sort((a,b)=>b.low_rated_count-a.low_rated_count).slice(0,3);
const good=k=>/^[\x00-\x7F]*$/.test(by[k])&&by[k].split(/\s+/).length>=12;
const cand={}; top.forEach(t=>{cand[t.name]=t._ids.filter(k=>rate[k]<=3&&good(k)).slice(0,60).map(k=>({id:k,text:by[k]}));});
const feeRe=/charge|brokerage|brokrage|fee|deduct|hidden|tax|interest|penalty/i;
const feePool=Object.keys(by).filter(k=>rate[k]<=3&&feeRe.test(by[k])).map(k=>({id:k,rating:rate[k],text:by[k]}));
const p='For each theme pick ONE real review quote (the most specific and vivid one, at least 8 words, copied EXACTLY from the review text, from a different review each time).\nThen, from FEE REVIEWS, describe ONE recurring confusion about brokerage and extra charges on trades, only from what reviews say.\nReturn ONLY JSON: {"quotes":[{"theme":str,"review_id":str,"quote":str}],"fee_issue":{"title":str,"what_users_are_confused_about":str}}\nTHEME REVIEWS: '+JSON.stringify(cand)+'\nFEE REVIEWS: '+JSON.stringify(feePool);
const clean=themes.map(({_ids,...r})=>r);
return [{json:{themes:clean,top_themes:top.map(t=>t.name),classified_pct:Math.round(100*Object.keys(assign).length/all.n),body:gb(p,{type:"OBJECT",properties:{quotes:{type:"ARRAY",items:{type:"OBJECT",properties:{theme:{type:"STRING"},review_id:{type:"STRING"},quote:{type:"STRING"}},required:["theme","review_id","quote"]}},fee_issue:{type:"OBJECT",properties:{title:{type:"STRING"},what_users_are_confused_about:{type:"STRING"}},required:["title","what_users_are_confused_about"]}},required:["quotes","fee_issue"]})}}];''',P()); link(g2,d)
g3=gem("Gemini: quotes + fee issue",P()); link(d,g3)
e2=code("Validate step 1, prep pulse",GBT+PARSE+r'''const s=$('Count, rank, prep quotes').first().json;
const all=$('Build review list').first().json;
const by={},rate={}; all.revs.forEach(r=>{by[r.id]=r.text;rate[r.id]=r.rating;});
const o=pj($input.first());
const quotes=o.quotes.slice(0,3);
const warnings=[];
if(quotes.length!==3) warnings.push('Expected 3 quotes, got '+quotes.length);
const fixQuote=q=>{
 const src=by[q.review_id]||''; if(src.includes(q.quote)) return;
 const words=(q.quote.match(/[A-Za-z0-9']+/g)||[]);
 if(words.length>=8){ try{ const m=src.match(new RegExp(words.map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join("[^A-Za-z0-9']+"),'i')); if(m){ q.quote=m[0]; return; } }catch(e){} }
 if(src){ q.quote=src.split(/\s+/).slice(0,30).join(' '); }
};
quotes.forEach(fixQuote);
quotes.forEach(q=>{
 if(!(by[q.review_id]||'').includes(q.quote)) warnings.push('Quote not found word-for-word in CSV: '+q.quote);
 if(q.quote.split(/\s+/).length<8) warnings.push('Quote shorter than 8 words: '+q.quote);
});
if(new Set(quotes.map(q=>q.review_id)).size!==quotes.length) warnings.push('Quotes are not from different reviews');
const feeRe=/charge|brokerage|brokrage|fee|tax|penalty/i, confRe=/hidden|unexpected|deduct|without (prior|inform|notice|my|btaye)|not transparent|poorly explained|surprise|extra charge|cut kr|cut hote|neglects to show|scam|cheat/i;
const ev=Object.keys(by).filter(k=>rate[k]<=3&&feeRe.test(by[k])&&confRe.test(by[k]));
const fee={title:o.fee_issue.title,what_users_are_confused_about:o.fee_issue.what_users_are_confused_about,evidence_count:ev.length,share_of_reviews_pct:Math.round(1000*ev.length/all.n)/10};
const facts={themes:s.themes,top_themes:s.top_themes,quotes,fee_issue:fee};
const today=new Date().toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'Asia/Kolkata'});
const p='Write an internal Weekly Product Pulse for the Groww product team. Use ONLY the facts below. Plain, direct English. Markdown.\nStructure, with exactly these headings:\n# Weekly Product Pulse: Groww ('+today+')\n_Source: '+all.n+' Play Store reviews, '+all.from+' to '+all.to+'_\n## Top themes   (3 short bullets, each with review count and average rating)\n## What users say   (the 3 quotes, copied exactly, in quotation marks)\n## Key observation   (2 sentences on what is going wrong or trending, including the fee confusion with its exact count and share)\n## Action ideas   (exactly 3 numbered, concrete ideas for the product team)\nHARD LIMIT: the whole note must be 230 words or fewer. Do not invent numbers. Return ONLY JSON: {"pulse":"<markdown text>"}\nFACTS: '+JSON.stringify(facts);
return [{json:{facts,warnings,today,body:gb(p,{type:"OBJECT",properties:{pulse:{type:"STRING"}},required:["pulse"]})}}];''',P()); link(g3,e2)
g4=gem("Gemini: weekly pulse",P()); link(e2,g4)
f=code("Check pulse, prep explainer",GBT+PARSE+r'''const prev=$('Validate step 1, prep pulse').first().json;
let pulse=pj($input.first()).pulse.trim();
const words=t=>(t.match(/\S+/g)||[]).length;
const warnings=[...prev.warnings];
if(words(pulse)>250) warnings.push('Pulse is '+words(pulse)+' words (limit 250)');
prev.facts.quotes.forEach(q=>{ if(!pulse.includes(q.quote)) warnings.push('Pulse changed a quote: '+q.quote); });
const FACTS_CHECKED='30 Nov 2026';
const facts=`Official Groww pages (read on ${FACTS_CHECKED}):
- Brokerage: Rs 20 or 0.1% of order value, whichever is lower, minimum Rs 5; per executed order.
- STT: delivery 0.1% on buy and sell; intraday 0.025% on sell only.
- Stamp duty: on the buy side (intraday 0.003%, delivery 0.015%).
- Exchange transaction charges and SEBI turnover fee apply (rates differ slightly between Groww pages, so do not quote them).
- GST 18% applies on brokerage, DP charges, auto square-off charges and some other fees.
- DP charge on selling delivery shares: Rs 16.5 from Groww plus Rs 3.25 to Rs 3.5 depository charge, plus GST. Intraday sells: no DP charge.
- Auto square-off of an open intraday position by the system: Rs 50 per position plus 18% GST (Rs 59).
- MTF: interest 14.95% a year on the funded amount; MTF brokerage 0.1% per order.`;
const p='Write the fee explainer for support staff. Users are confused about: '+prev.facts.fee_issue.what_users_are_confused_about+'\nUsing ONLY the facts below, write AT MOST 6 bullet points that explain brokerage and the extra charges on a trade clearly. Neutral, facts-only tone, no advice, no promises, no numbers beyond the facts. Return ONLY JSON: {"bullets":[str]}\nFACTS:\n'+facts;
return [{json:{facts:prev.facts,pulse,warnings,today:prev.today,factsChecked:FACTS_CHECKED,body:gb(p,{type:"OBJECT",properties:{bullets:{type:"ARRAY",items:{type:"STRING"}}},required:["bullets"]})}}];''',P()); link(g4,f)
g5=gem("Gemini: fee explainer",P()); link(f,g5)
h=code("Check explainer, build approval page",PARSE+r'''const prev=$('Check pulse, prep explainer').first().json;
const bullets=pj($input.first()).bullets.slice(0,6);
const sources=[{title:'Groww pricing: stocks',url:'https://groww.in/pricing/stocks'},{title:'Groww Help: what are the different charges mentioned in the report',url:'https://groww.in/help/stocks/sx-reports/what-are-the-different-charges-mentioned-in-the-report'}];
const warnings=[...prev.warnings];
if(bullets.length>6) warnings.push('More than 6 bullets');
const explainer='# Groww: what you pay on a trade, besides brokerage\n\n'+bullets.map(b=>'- '+b).join('\n')+'\n\nSources:\n'+sources.map(s=>'- '+s.title+': '+s.url).join('\n')+'\n\nLast checked: '+prev.factsChecked;
const subject='Weekly Product Pulse + Customer Clarification — '+prev.today;
const emailBody=prev.pulse+'\n\n---\nSupport snippet (reusable fee explanation)\n\n'+explainer+'\n\n(Draft only. Not sent.)';
const entry={date:prev.today,top_themes:prev.facts.top_themes,weekly_pulse:prev.pulse,identified_fee_issue:prev.facts.fee_issue.title,explanation_bullets:bullets,source_links:sources.map(s=>s.url)};
const tl=entry.top_themes.map((t,i)=>(i+1)+'. '+(t.name||t)+(t.count!==undefined?' ('+t.count+' reviews'+(t.avg_rating!==undefined?', avg '+t.avg_rating+' stars':'')+')':'')).join('\n');
const docText='\n\n===== '+prev.today+' =====\ndate: '+entry.date+'\n\ntop_themes:\n'+tl+'\n\nweekly_pulse:\n'+entry.weekly_pulse+'\n\nidentified_fee_issue: '+entry.identified_fee_issue+'\n\nexplanation_bullets:\n'+bullets.map(b=>'- '+b).join('\n')+'\n\nsource_links:\n'+entry.source_links.map(u=>'- '+u).join('\n')+'\n';
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;');
const html='<h3>Checks</h3><p>'+(warnings.length?'<b>Warnings:</b><br>'+warnings.map(esc).join('<br>'):'All automatic checks passed.')+'</p><h3>Weekly pulse</h3><pre style="white-space:pre-wrap">'+esc(prev.pulse)+'</pre><h3>Fee explainer</h3><pre style="white-space:pre-wrap">'+esc(explainer)+'</pre><p><b>Nothing has been saved or drafted yet.</b> Choose Approve to append to the Google Doc and create a Gmail draft (it is never sent). Choose Reject to stop.</p>';
return [{json:{subject,emailBody,docText,entry,warnings,approvalHtml:html}}];''',P()); link(g5,h)
ap=add("Approval gate: Approve or Reject","n8n-nodes-base.form",2.5,{
 "formFields":{"values":[{"fieldType":"html","html":"={{ $json.approvalHtml }}"},{"fieldLabel":"Decision","fieldType":"dropdown","fieldOptions":{"values":[{"option":"Approve"},{"option":"Reject"}]},"requiredField":True}]},
 "options":{"formTitle":"Approval needed","buttonLabel":"Submit decision"}},P()); link(h,ap)
iff=add("Approved?","n8n-nodes-base.if",2.2,{"conditions":{"options":{"caseSensitive":True,"leftValue":"","typeValidation":"strict","version":2},"conditions":[{"id":nid(),"leftValue":"={{ $json.Decision }}","rightValue":"Approve","operator":{"type":"string","operation":"equals"}}],"combinator":"and"},"options":{}},P()); link(ap,iff)
doc=add("Append entry to Google Doc","n8n-nodes-base.googleDocs",2,{
 "operation":"update","documentURL":"https://docs.google.com/document/d/10LF20PD3SDL2TZyU-PxDZ19PZGDmyXkls4r1_oNqz2w/edit",
 "actionsUi":{"actionFields":[{"action":"insert","text":"={{ $('Check explainer, build approval page').first().json.docText }}"}]}},[x+240,200]); link(iff,doc,0)
gm=add("Create Gmail draft (never sent)","n8n-nodes-base.gmail",2.1,{
 "resource":"draft","operation":"create",
 "subject":"={{ $('Check explainer, build approval page').first().json.subject }}",
 "emailType":"text","message":"={{ $('Check explainer, build approval page').first().json.emailBody }}","options":{}},[x+480,200]); link(doc,gm)
ok=add("Done: approved","n8n-nodes-base.form",2.5,{"operation":"completion","completionTitle":"Approved","completionMessage":"The entry was appended to the Google Doc and an email draft was created in Gmail. Nothing was sent.","options":{}},[x+720,200]); link(gm,ok)
no=add("Done: rejected","n8n-nodes-base.form",2.5,{"operation":"completion","completionTitle":"Rejected","completionMessage":"Nothing was saved and no draft was created.","options":{}},[x+480,420]); link(iff,no,1)
wf={"name":"Groww Review Pulse (Milestone 5)","nodes":nodes,"connections":conns,"settings":{"executionOrder":"v1"}}
json.dump(wf,open("groww_review_pulse.workflow.json","w"),indent=1,ensure_ascii=False)
print(len(nodes),"nodes")
