'use strict';
const $=s=>document.querySelector(s), main=$('main'), modal=$('dialog');
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
const fileID=url=>String(url).match(/^https:\/\/drive\.google\.com\/(?:file\/d\/|open\?id=)([\w-]+)/)?.[1];
const link=url=>fileID(url)?'<a target="_blank" rel="noopener noreferrer" href="https://drive.google.com/file/d/'+fileID(url)+'/view">الأصل في Drive ↗</a>':'';
function photo(url,name,lazy=true){
 const local=window.localImages[url];
 const src=local?'photos/'+local+'.webp':'';
 return src?'<img '+(lazy?'loading="lazy"':'')+' src="'+esc(src)+'" alt="'+esc(name)+'" referrerpolicy="no-referrer">':'الصورة غير متاحة';
}
function zoom(url,name){return '<button class="zoom" aria-label="تكبير '+esc(name)+'">'+photo(url,name,false)+'</button>'}
let rows=window.collection,cat='',query='',wear='',position=0,status='آخر تحديث للمحتوى · '+window.buildTime;
const categories=['','Casual','Smart Casual','Dressy','Relaxed Home','Beach'];
const labels=['الكل','كاجوال','سمارت كاجوال','رسمي','هوم','شاطئ'];
function cards(){
 const matches=rows.filter(r=>(!cat||r.cat===cat)&&(!wear||(wear==='yes')===!!r.wears.length)&&
 [r.o[0],r.o[1],r.cat,r.o[3],r.o[4],r.o[13],...r.items.flatMap(x=>[x[0],x[1],x[5]]),...r.wears.flatMap(x=>[x[9],x[3]])].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
 $('#count').textContent=matches.length+' / '+rows.length;
 $('#results').innerHTML=matches.length?'<div class="grid">'+matches.map(({o,name,version,cat},j)=>'<a href="#'+encodeURIComponent(o[0])+'">'+photo(version[4],name,j>3)+'<h3>'+esc(name)+'</h3><small dir="ltr">'+esc(cat)+' · '+esc(o[0])+'</small></a>').join('')+'</div>':'<div class="empty">ما فيه إطلالات معتمدة تطابق اختيارك.<br><button id="reset">عرض الكل</button></div>';
 if($('#reset'))$('#reset').onclick=()=>{cat=query=wear='';gallery()};
}
function gallery(){
 main.innerHTML='<div class="line"><h1>إطلالاتي</h1><small id="count" dir="ltr"></small></div><nav>'+labels.map((l,n)=>'<button aria-pressed="'+(categories[n]===cat)+'">'+l+'</button>').join('')+'</nav><div class="tools"><input type="search" placeholder="ابحث باسم الإطلالة أو القطعة" aria-label="بحث"><select aria-label="سجل الارتداء"><option value="">كل الإطلالات</option><option value="yes">سبق لبستها</option><option value="no">ما لبستها</option></select></div><div id="results"></div><footer>'+esc(status)+'</footer>';
 document.querySelectorAll('nav button').forEach((b,n)=>b.onclick=()=>{cat=categories[n];gallery()});
 $('input').value=query;$('input').oninput=e=>{query=e.target.value;cards()};
 $('select').value=wear;$('select').onchange=e=>{wear=e.target.value;cards()};cards();
}
function details({o,name,version:v,items,wears,cat}){
 main.innerHTML='<a href="#" class="back">→ كل الإطلالات</a><div class="detail"><div class="hero">'+zoom(v[4],name)+'</div><article><small dir="ltr">'+esc([o[0],v[1],cat].join(' · '))+'</small><h1>'+esc(name)+'</h1><p class="muted">'+esc(o[13])+'</p><h2>متى ألبسه؟</h2><p>'+esc(o[3])+'</p><p class="muted">'+esc(o[4])+'</p><h2>طريقة اللبس</h2><p>'+esc(v[3]||o[11])+'</p><div class="section"><h2>القطع المستخدمة</h2><div class="pieces">'+items.map(x=>'<div class="piece">'+zoom(x[12],x[1])+'<h3>'+esc(x[1])+'</h3><small dir="ltr">'+esc([x[0],x[5]].filter(Boolean).join(' · '))+'</small><br>'+link(x[12])+'</div>').join('')+'</div></div><div class="section"><h2>سجل الارتداء</h2>'+(wears.map(x=>'<div class="worn"><small dir="ltr">'+esc([x[0],x[7]].filter(Boolean).join(' · '))+'</small><p>'+esc([x[3],x[8],x[9]?'مع '+x[9]:''].filter(Boolean).join(' · '))+'</p><p>'+esc(x[4])+'</p>'+(x[5]?zoom(x[5],'صورة الارتداء'):'')+'</div>').join('')||'ما فيه ارتداء مسجّل حتى الآن.')+'</div></article></div>';
}
history.scrollRestoration='manual';
function route(){
 const id=location.hash.slice(1),record=rows.find(x=>x.o[0]===id);
 if(modal.open)modal.close();
 if(record)details(record);else gallery();
 if(status.startsWith('تعذّر'))main.insertAdjacentHTML('afterbegin','<div class="note">'+esc(status)+'</div>');
 window.scrollTo(0,record?0:position);
}
main.addEventListener('click',e=>{
 if(e.target.closest('.grid a'))position=scrollY;
 const im=e.target.closest('.zoom')?.querySelector('img');
 if(im){$('dialog img').src=im.src;$('dialog img').alt=im.alt;modal.showModal()}
});
modal.onclick=()=>modal.close();
main.addEventListener('error',e=>{if(e.target.tagName==='IMG')e.target.alt='تعذّر تحميل الصورة · '+e.target.alt},true);
window.onhashchange=route;
route();
