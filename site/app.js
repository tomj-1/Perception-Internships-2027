const $=id=>document.getElementById(id), esc=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';')
const key='fieldview27:',last=localStorage.getItem(key+'visit')||'', state=id=>localStorage.getItem(key+id)
let data
const date=s=>s?s.slice(0,10):'Unknown'
function render(){
 const view=$('view').value, q=$('query').value.toLowerCase(),area=$('area').value
 const rows=data.jobs.filter(j=>(view==='Open'?j.status!=='Expired'&&state(j.id)!=='Ignored':view==='Expired'?j.status===view:state(j.id)===view)
 &&(!area||j.region===area)&&(!$('fresh').checked||j.discovered>last)&&(!$('season').checked||j.summer)
 &&[j.company,j.title,j.location,j.topic,...j.skills].join(' ').toLowerCase().includes(q))
 const rank={US:0,International:1,Unknown:2}
 rows.sort([(a,b)=>rank[a.region]-rank[b.region]||b.summer-a.summer||b.score-a.score,(a,b)=>b.discovered.localeCompare(a.discovered),(a,b)=>b.posted.localeCompare(a.posted),(a,b)=>a.company.localeCompare(b.company)][$('sort').selectedIndex])
 $('count').textContent=rows.length+' results · '+view+' · '+$('sort').value
 $('cards').innerHTML=rows.map(j=>'<article><div class=line><small>'+esc(j.company)+'</small><span class=score>'+j.score+' / 100</span></div><h2>'+esc(j.title)+'</h2>'+esc(j.location)+' · '+esc(j.pay)+'<p>'+esc(j.eligibility)+' · '+(j.summer?'Summer 2027 indicated':'Season unclear')+' · '+j.status+'</p>'+[j.topic,...j.skills].map(x=>'<span class=tag>'+esc(x)+'</span>').join('')+'<div class=muted>Posted '+esc(date(j.posted))+' · Found '+date(j.discovered)+'</div><div class=bar>'+['Saved','Applied','Ignored'].map(x=>'<button data-id="'+j.id+'" aria-pressed="'+(state(j.id)===x)+'" class="'+(state(j.id)===x?'on':'')+'">'+x+'</button>').join('')+(j.status!=='Expired'&&j.url.startsWith('https://')?'<a target=_blank rel="noopener noreferrer" href="'+esc(j.url)+'">View & apply ↗</a>':'')+'</div></article>').join('')||'<article>No matching listings. Try broadening the filters or check Coverage.</article>'
}
function coverage(){
 const all=Object.entries(data.sources), good=all.filter(([k,v])=>v.ok), n=new Set(good.filter(([k])=>!k.startsWith('GitHub:')).map(([k,v])=>v.name.toLowerCase().replace(/[^a-z0-9]/g,''))).size
 $('stats').innerHTML=[[n,'Unique working labels'],[new Set(good.filter(([k,v])=>v.signals?.length).map(([k,v])=>v.name.toLowerCase().replace(/[^a-z0-9]/g,''))).size,'With sector keywords'],[good.length,'Working sources'],[all.length-good.length,'Failed or partial'],[all.reduce((a,[k,v])=>a+(v.read||0),0),'Descriptions read']].map(([a,b])=>'<div><b>'+a+'</b>'+b+'</div>').join('')
 $('sources').innerHTML=all.sort().filter(([k,v])=>(k+' '+v.name+' '+(v.signals||[]).join(' ')).toLowerCase().includes($('lookup').value.toLowerCase())&&[true,v.ok,!v.ok][$('condition').selectedIndex]).map(([k,v])=>'<div class="source '+(v.ok?'':'bad')+'"><b>'+esc(v.name)+'</b> · '+esc(k)+' · '+(v.ok?'Working':'Failed or partial')+' · '+(v.read||0)+' read<div>'+esc((v.signals||[]).join(' · '))+' '+esc(v.error)+'</div></div>').join('')
}
$('cards').onclick=e=>{let b=e.target,id=b.dataset.id;if(!id)return;if(state(id)===b.textContent)localStorage.removeItem(key+id);else localStorage.setItem(key+id,b.textContent);render()}
for(const id of ['health','roles'])$(id).onclick=()=>{let h=id==='health';$('coverage').hidden=!h;$('board').hidden=h;$('roles').classList.toggle('on',!h);$('health').classList.toggle('on',h);document.querySelector('h1').textContent=h?'Source coverage':'Perception internships';if(h&&data)coverage()}
document.oninput=()=>{if(data)$('board').hidden?coverage():render()}
fetch('data.json',{cache:'no-store'}).then(r=>r.json()).then(d=>{data=d;$('sync').textContent='Summer 2027  /  Updated '+new Date(d.updated).toLocaleString();render();if($('board').hidden)coverage();localStorage.setItem(key+'visit',d.updated)}).catch(()=>$('sync').textContent='Snapshot unavailable · Try again later')
