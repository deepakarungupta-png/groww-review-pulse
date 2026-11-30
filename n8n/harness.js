// Runs the workflow's Code nodes in order against the real CSV and real Gemini (not n8n itself).
const fs=require('fs'); const wf=require('./groww_review_pulse.workflow.json');
const KEY=process.env.GEMINI_API_KEY; const code=n=>wf.nodes.find(x=>x.name===n).parameters.jsCode;
const out={}; // node name -> items
const run=(name,input)=>{ const fn=new Function('$input','$',`return (function(){${code(name)}})()`);
  const $input={all:()=>input,first:()=>input[0]}; const $=nm=>({first:()=>out[nm][0],all:()=>out[nm]});
  const r=fn($input,$); out[name]=r; return r; };
const gem=async items=>Promise.all(items.map(async it=>{const r=await fetch('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key='+KEY,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(it.json.body)});const j=await r.json(); if(!j.candidates) console.error("GEMINI ERR",JSON.stringify(j).slice(0,300)); return {json:j};}));
(async()=>{
 const csv=fs.readFileSync('../data/reviews.csv','utf8'); const {parse}=(()=>{try{return require('csv-parse/sync')}catch(e){return {}}})();
 // tiny CSV parser
 const rows=[];let cur=[],f='',q=false;for(let i=0;i<csv.length;i++){const c=csv[i];if(q){if(c=='"'){if(csv[i+1]=='"'){f+='"';i++}else q=false}else f+=c}else if(c=='"')q=true;else if(c==','){cur.push(f);f=''}else if(c=='\n'){cur.push(f);rows.push(cur);cur=[];f=''}else if(c!='\r')f+=c}
 const h=rows.shift(); const items=rows.filter(r=>r.length==h.length).map(r=>({json:Object.fromEntries(h.map((k,i)=>[k,r[i]]))}));
 let a=run('Build review list',items); let b=run('Prep: define themes',a);
 let g1=await gem(b); out['Gemini: define themes']=g1;
 let c=run('Prep: assign batches',g1); let g2=await gem(c); out['Gemini: assign reviews (per batch)']=g2;
 let d=run('Count, rank, prep quotes',g2); let g3=await gem(d);
 let e=run('Validate step 1, prep pulse',g3); let g4=await gem(e);
 let ff=run('Check pulse, prep explainer',g4); let g5=await gem(ff);
 let h2=run('Check explainer, build approval page',g5);
 const j=h2[0].json; console.log('WARNINGS',j.warnings); console.log(j.subject); console.log(j.emailBody); console.log('\nDOC TEXT:\n'+j.docText.slice(0,600));
 console.log('top',d[0].json.top_themes, d[0].json.themes.map(t=>[t.name,t.review_count]));
})().catch(e=>{console.error('ERR',e);process.exit(1)});
