const $=id=>document.getElementById(id);
const paths=[
'M3 10 12 3l9 7v11h-6v-7H9v7H3Z',
'M5 5h14v16H5z M9 3h6v4H9z M9 12h6m-6 4h4',
'M3 17V5h12v12H8m7-9h4l3 5v4h-2m-5 0h1 M8 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0m12 0a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
'M4 17a9 9 0 1 1 4 3l-5 1z M8 10h8m-8 4h5',
'M3 10a9 9 0 1 1 1 7 M3 4v6h6m3-3v6l3 2',
'M9 5l7 7-7 7','M6 6l12 12M6 18 18 6',
'M3 7 8 3q4 6 8 0l5 4-3 5-2-1v10H8V11l-2 1Z',
'M3 7l9-4 9 4v10l-9 4-9-4ZM3 7l9 4 9-4m-9 4v10M7 5l9 4v4'
];
const icon=(i,s=21)=>'<svg aria-hidden="true" width="'+s+'" height="'+s+'" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="'+paths[i]+'"/></svg>';
const safe=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const rp=v=>'Rp'+v.toLocaleString('id-ID');
let offset=0;
const hour=3600000, now=()=>Date.now()+offset;
const date=t=>new Date(t).toLocaleString('id-ID',{timeZone:'Asia/Jakarta',year:'numeric',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})+' WIB';
const local=t=>new Date(t+7*hour).toISOString().slice(0,16);
let cfg, orders=[];
const shipping=o=>o.shipping;
const price=o=>o.total;
const names=['Beranda','Pesanan','Kurir','Follow-up','Riwayat'];
const stages=['Menunggu jemput','Dijemput','Di outlet','Antre cuci','Dicuci','Dikeringkan','Dikemas','Siap','Diantar','Selesai','Dibatalkan'];
let page=0;
const active=o=>o.state<9;
const urgent=o=>o.urgent;
const needs=o=>o.reminder;
const follow=o=>o.follow;
const courier=o=>o.state<2||(o.send&&[7,8].includes(o.state));
const timing=o=>o.state<2?o.slot:o.state<7?o.due:o.delivery;
function hint(o){
 if(o.state===10)return 'Dibatalkan sebelum jemput';
 if(o.state===9)return 'Diserahkan · '+(o.paid?'Lunas':'Belum lunas');
 if(o.state===0)return 'Jemput · '+date(o.slot);
 if(o.state===1)return 'Perjalanan ke outlet';
 if(o.state===2)return 'Menunggu timbangan';
 if(o.state===8)return 'Menuju pelanggan';
 if(o.state===7)return o.delivery?'Antar · '+date(o.delivery):o.send?'Konfirmasi waktu antar':'Ambil di outlet';
 return (o.due<now()?'Terlambat · ':'Tenggat · ')+date(o.due);
}
const status=o=>o.state===7?(o.send?'Siap antar':'Siap diambil'):stages[o.state];
const remaining=t=>t<=now()?'Lewat tenggat':Math.ceil((t-now())/60000)+' menit lagi';
function render(){
 $('nav').innerHTML=names.map((n,i)=>'<button '+(i===page?'aria-current="page"':'')+' data-page="'+i+'">'+icon(i)+n+(i===3&&orders.some(follow)?'<span class="count">'+orders.filter(follow).length+'</span>':'')+'</button>').join('');
 $('title').textContent=['Halo, Admin',...names.slice(1)][page];
 $('desc').textContent=[cfg.name+' · '+date(now()),'Cari dan perbarui tahap cucian.','Jadwal jemput dan antar pelanggan.','Periksa draf sebelum menghubungi pelanggan.','Pesanan selesai dan dibatalkan.'][page];
 const priority=orders.filter(urgent).sort((a,b)=>a.due-b.due)[0]||orders.filter(o=>o.state===0&&o.slot-now()<=hour/2).sort((a,b)=>a.slot-b.slot)[0]||orders.find(needs);
 $('hero').innerHTML=page||!priority?'':'<button class="banner" data-id="'+priority.id+'"><span class="art"><svg viewBox="0 0 110 90" width="96" height="82" stroke="#17150e" stroke-width="2.4" fill="none" stroke-linecap="round" aria-hidden="true"><path d="M49 13h16M57 13v8m18 6 6-7m-4-3 8 7M16 36h12M9 47h15M15 58h12"/><circle cx="57" cy="50" r="29" fill="#fff"/><path d="M57 28v22l16 9a19 19 0 0 0-16-31" fill="#c6e5d9"/><circle cx="57" cy="50" r="3" fill="#111"/><path d="M35 50h3m19 18v4M91 38l4-4m-1 13h6"/></svg></span><span><strong>'+safe(priority.name)+' · '+(needs(priority)?'Perlu dihubungi':priority.state===0?(priority.slot<now()?'Jemput terlambat':'Jemput '+remaining(priority.slot)):remaining(priority.due))+'</strong><small>'+priority.id+' · '+(needs(priority)?'Belum ada konfirmasi sejak kemarin':hint(priority))+'</small></span>'+icon(5,18)+'</button>';
 $('new').hidden=page>1;$('more').hidden=page!==0;$('search').hidden=page!==1;
 renderList();
}
function renderList(){
 const query=page===1?$('search').value.trim().toLowerCase().replace(/^08(?=\d)/,'628'):'';
 let rows=orders.filter([active,()=>true,courier,follow,o=>!active(o)][page]).filter(o=>(o.id+' '+o.name+' '+o.phone).toLowerCase().includes(query));
 if(page===1)rows.sort((a,b)=>Number(active(b))-Number(active(a))||b.created-a.created);
 else if(page===2)rows.sort((a,b)=>(timing(a)||Infinity)-(timing(b)||Infinity));
 else if(page!==4)rows.sort((a,b)=>Number(urgent(b))-Number(urgent(a))||(timing(a)||Infinity)-(timing(b)||Infinity));
 $('label').textContent=['Pesanan aktif','Daftar pesanan','Tugas kurir','Perlu dihubungi','Riwayat pesanan'][page]+' ('+rows.length+')';
 $('list').innerHTML=rows.map(o=>'<button class="order" data-id="'+o.id+'">'+icon(courier(o)?2:o.state>=7?8:7,29)+'<span class="info"><small>'+o.id+' · '+(o.kg?o.kg.toLocaleString("id-ID")+' kg · '+rp(price(o)):'Belum ditimbang')+'</small><strong>'+safe(o.name)+'</strong><small class="'+(urgent(o)||o.state===0&&o.slot-now()<=hour/2?'late':'')+'">'+(page===3?topic(o):hint(o))+'</small></span><span class="tag '+(o.state>=7&&o.state<=9?'done':'')+'">'+status(o)+'</span>'+icon(5,17)+'</button>').join('')||'<p id="empty">Tidak ada pesanan yang sesuai.</p>';
}
function change(i){page=i;$('search').value='';render();window.scrollTo(0,0)}
$('nav').onclick=e=>{let t=e.target.closest('[data-page]');if(t)change(+t.dataset.page)};
$('more').onclick=()=>change(1);$('search').oninput=renderList;
document.querySelector('main').onclick=e=>{let t=e.target.closest('[data-id]');if(t)detail(orders.find(o=>o.id===t.dataset.id))};
const modal=$('modal');
function show(title,sub,content){
 modal.innerHTML='<header class="pair"><div><small>'+safe(sub)+'</small><h2 id="modalTitle">'+safe(title)+'</h2></div><button class="close" aria-label="Tutup">'+icon(6)+'</button></header>'+content;
 modal.querySelector('.close').onclick=()=>modal.close();
 if(!modal.open)modal.showModal();modal.scrollTop=0;
}
const weight='<label>Berat aktual (kg)<input name="kg" type="number" min="0.01" max="999" required step="0.01" placeholder="4" inputmode="decimal"></label>';
const schedule=(title,value)=>'<label>'+title+' (WIB)<input type="datetime-local" name="slot" min="'+local(now())+'" value="'+local(value)+'" required></label>';
$('new').onclick=()=>{
 show('Pesanan baru',cfg.name,'<form id="form" class="stack"><label>Nama pelanggan<input name="customer" maxlength="60" required pattern=".*\\S.*" placeholder="Nama lengkap"></label><label>Nomor WhatsApp<input name="phone" type="tel" pattern="[0-9]{9,15}" placeholder="08…" required></label><div class="flex fields"><label>Penerimaan<select name="pick"><option value="0">Di outlet</option><option value="1">Dijemput</option></select></label><label>Pengembalian<select name="send"><option value="0">Diambil</option><option value="1">Diantar</option></select></label></div><label>Alamat<input name="address" required maxlength="140" pattern=".*\\S.*"></label>'+schedule('Jadwal jemput',now()+hour)+weight+'<div id="quote" class="box"></div><button class="btn">Buat pesanan</button></form>');
 const f=$('form'),v=f.elements,requestId=crypto.randomUUID(),version=cfg.version;
 const {fee,tariff,hours}=cfg;
 let autofilled={};
 v.phone.oninput=()=>{
   for(const name of ['customer','address']){
     if(v[name].value===autofilled[name])v[name].value='';
   }
   autofilled={};
 };
 v.phone.onchange=async()=>{
  const phone=v.phone.value;
  if(!v.phone.checkValidity())return;
  try{
   const saved=await api('/customer',{phone});
   if(phone!==v.phone.value||!saved.name)return;
   if(!v.customer.value)v.customer.value=autofilled.customer=saved.name;
   if(!v.address.value&&v.customer.value.trim()===saved.name)v.address.value=autofilled.address=saved.address;
  }catch(err){alert(err.message)}
 };
 function refresh(){
 const pick=+v.pick.value,send=+v.send.value;
 for(const [el,hide] of [[v.address,!pick&&!send],[v.slot,!pick],[v.kg,!!pick]]){
 el.disabled=hide;el.parentElement.hidden=hide}
 const cost=(pick+send)*fee;
 $('quote').textContent='Reguler · '+rp(tariff)+'/kg · '+hours+' jam. Ongkos '+rp(cost)+'. '+(pick?'Nota terbit setelah ditimbang di outlet.':'Total '+rp(Math.round(Math.round(Math.max(0,+v.kg.value)*1000)*tariff/1000)+cost)+'.');
 }
 f.oninput=refresh;refresh();
 f.onsubmit=e=>{
 e.preventDefault();
 const pick=!!+v.pick.value,send=!!+v.send.value;
 save('/orders',{name:v.customer.value.trim(),phone:v.phone.value,address:v.address.value.trim(),
    pick,send,kg:v.kg.value,slot:pick?Date.parse(v.slot.value+'+07:00'):null,requestId,version},'new');
 };
};
function topic(o){
 if(needs(o))return 'Pengingat setelah 24 jam';
 if(o.state===0)return 'Konfirmasi jemput';
 if(o.state===7)return o.send?'Konfirmasi antar':'Siap diambil';
 if(o.state===8)return 'Dalam perjalanan';
 if(o.state===9)return 'Bukti serah terima';
 return 'Nota dan estimasi siap';
}
function message(o){
 const prefix='Halo Kak '+o.name+', ';
 const ref='pesanan '+o.id;
 if(o.state===0)return prefix+'kami akan menjemput cucian untuk '+ref+' pada '+date(o.slot)+'. Apakah waktunya sesuai?';
 if(o.state===7)return prefix+(needs(o)?'kami ingatkan kembali, ':'')+ref+' sudah siap. '+(o.send?'Kapan kami bisa mengantar cucian Kakak?':'Kapan Kakak bisa mengambilnya di outlet?');
 if(o.state===8)return prefix+ref+' sedang kami antar. Mohon pastikan ada penerima di alamat tujuan.';
 if(o.state===9)return prefix+ref+' sudah diserahkan. '+(o.paid?'Pembayaran lunas.':'Sisa tagihan '+rp(price(o))+'.')+' Terima kasih!';
 return prefix+ref+' seberat '+o.kg.toLocaleString('id-ID')+' kg × '+rp(o.tariff)+'/kg, ongkos '+rp(shipping(o))+'. Total '+rp(price(o))+' ('+(o.paid?'lunas':'belum dibayar')+'). Estimasi siap '+date(o.due)+'.';
}
const row=(a,b)=>'<div class="pair"><span>'+a+'</span><b>'+b+'</b></div>';
function detail(o){
 const s=o.state;
 const step=['Konfirmasi sudah dijemput','Terima di outlet','Terbitkan nota','Mulai cuci','Mulai keringkan','Mulai pengemasan','Lolos cek · Tandai siap',o.send?(o.delivery?'Mulai antar':'Simpan jadwal antar'):'Konfirmasi sudah diambil','Konfirmasi sudah diterima'][s];
 const bill=o.kg?'<div class="receipt"><b>'+safe(o.outlet)+' · Nota '+o.id+' / v'+o.revision+'</b><p class="muted">'+safe(o.name)+' · Reguler '+o.hours+' jam</p><small>'+date(o.issued)+'</small>'+row(o.kg.toLocaleString('id-ID')+' kg × '+rp(o.tariff),rp(price(o)-shipping(o)))+row('Ongkos perjalanan',rp(shipping(o)))+'<div class="pair total"><b>Total</b><b>'+rp(price(o))+'</b></div>'+row(o.paid?'Lunas':'Sisa tagihan',rp(o.paid?0:price(o)))+'<small>Estimasi siap · '+date(o.due)+'</small></div><div class="flex"><button class="btn second" id="print" type="button">Cetak nota</button>'+(!o.paid?'<button class="btn second" id="pay" type="button">Catat lunas</button>':'')+'</div>':'';
 const draft=(follow(o)||s===9||s>=3&&s<=6&&!o.notified)?'<div class="box"><b>Draf WhatsApp · '+topic(o)+'</b><textarea aria-label="Draf pesan" rows="4">'+safe(message(o))+'</textarea><button id="copy" class="text">Salin pesan</button><small>Salin dan kirim manual. Tandai setelah pesan terkirim.</small>'+(s!==9?'<button id="handled" class="text">Tandai sudah dihubungi</button>':'')+'</div>':'';
 const plan=s===7&&o.send&&!o.delivery;
 show(o.name,o.id+' · '+status(o),'<div class="stack"><div class="steps">'+Array.from({length:10},(_,i)=>'<span class="'+(i<=s&&s!==10?(s>=7?'ready':'filled'):'')+'"></span>').join('')+'</div><div><b>'+hint(o)+'</b><p class="muted">'+(o.pick?'Jemput':'Masuk di outlet')+' → '+(o.send?'Antar ke rumah':'Ambil sendiri')+'</p><p class="muted">'+safe([o.phone,o.address].filter(Boolean).join(' · '))+'</p></div>'+
 (step?'<form id="advance" class="stack">'+(s===2?weight:'')+(plan?schedule('Jadwal antar',now()+hour):'')+((s===7&&!o.send||s===8)?'<label>Nama penerima<input name="receiver" required pattern=".*\\S.*" maxlength="60"></label>':'')+'<button class="btn">'+step+'</button></form>':'')+
 (o.receiver?'<small>Diterima '+safe(o.receiver)+' · '+date(o.finished)+'</small>':'')+
 ([0,8].includes(s)?'<button id="retry" class="text">Gagal '+(s===0?'jemput':'antar')+' · Jadwalkan ulang</button>':'')+
 (s===0?'<button id="cancel" class="text">Batalkan penjemputan</button>':'')+
 (o.reason?'<small>Kendala terakhir · '+safe(o.reason)+'</small>':'')+
 (page===3?draft+bill:bill+draft)+
 (s>=3&&s<=7&&!o.paid?'<button id="correct" class="text">Koreksi berat</button>':'')+
 '<details id="audit"><summary>Riwayat perubahan</summary><div id="events" class="box"></div></details>'+
 (s===7&&!o.delivery&&!o.handled?'<button id="answered" class="text">Sudah dibalas · Hentikan pengingat</button>':'')+'</div>');
 const path='/orders/'+o.id;
 const act=(action,extra={},close=false)=>save(path,{action,version:o.version,...extra},close?'close':'detail');
 const slotOf=v=>Date.parse(v.slot.value+'+07:00');
 if($('advance'))$('advance').onsubmit=e=>{
   e.preventDefault();
   const v=e.target.elements;
   if(plan)return act('plan',{slot:slotOf(v)});
   if(v.receiver&&!o.paid&&!confirm('Masih ada tagihan '+rp(o.total)+'. Serahkan dengan status belum lunas?'))return;
   act('advance',{kg:v.kg?.value,receiver:v.receiver?.value.trim()});
 };
 if($('handled'))$('handled').onclick=()=>act('contact',{reminder:needs(o)},true);
 if($('answered'))$('answered').onclick=()=>act('answered',{},true);
 if($('print'))$('print').onclick=()=>window.print();
 if($('pay'))$('pay').onclick=()=>{if(confirm('Pembayaran '+rp(price(o))+' sudah diterima?'))act('pay')};
 if($('cancel'))$('cancel').onclick=()=>{if(confirm('Batalkan penjemputan '+o.id+'?'))act('cancel')};
 if($('copy'))$('copy').onclick=async e=>{
   const input=modal.querySelector('textarea');
   try{await navigator.clipboard.writeText(input.value);e.target.textContent='Pesan tersalin'}
   catch{input.select();alert('Salin pesan yang dipilih secara manual.')}
 };
 if($('retry'))$('retry').onclick=()=>{
   show('Atur ulang jadwal',o.id,'<form class="stack" id="reschedule"><label>Kendala<input name="reason" required maxlength="120"></label>'+schedule(s?'Antar ulang':'Jemput ulang',now()+hour)+'<button class="btn">Simpan jadwal</button></form>');
   $('reschedule').onsubmit=e=>{
     e.preventDefault();const v=e.target.elements;
     act('reschedule',{reason:v.reason.value.trim(),slot:slotOf(v)});
   };
 };
 if($('correct'))$('correct').onclick=()=>{
   show('Koreksi berat',o.id,'<form class="stack" id="revision">'+weight+'<label>Alasan koreksi<input name="reason" required maxlength="120"></label><p>Nota lama disimpan. Beri tahu pelanggan tentang total baru.</p><button class="btn">Terbitkan revisi</button></form>');
   $('revision').onsubmit=e=>{
     e.preventDefault();const v=e.target.elements;
     act('correct',{kg:v.kg.value,reason:v.reason.value.trim()});
   };
 };
 $('audit').ontoggle=async e=>{
   if(!e.target.open)return;
   const box=$('events');
   try{
     const logs=await api(path+'/history');
     box.innerHTML=logs.map(i=>'<div><small>'+date(i.at)+'</small><p>'+safe(i.action)+' '+safe(i.detail)+'</p></div>').join('');
   }catch(err){box.textContent=err.message}
 };
}

let busy=false, generation=0;
async function api(path,data){
 let response;
 try{
  response=await fetch('/api'+path,data===undefined?{}:{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)
  });
 }catch{throw new Error('Server tidak terhubung. Jalankan Mulai Bilas.cmd dan periksa pesanan sebelum mencoba lagi.')}
 const result=await response.json();
 if(!response.ok){
   if(response.status===401&&path!=='/login')location.reload();
   const err=new Error(result.error);err.status=response.status;throw err;
 }
 return result;
}
function flash(message){
 $('flash').hidden=!message;
 $('flash').textContent=message;
}
async function refreshOrders(){
 const token=++generation;
 const snapshot=await api('/orders');
 if(token!==generation)return;
 cfg=snapshot.settings;orders=snapshot.orders;offset=snapshot.time-Date.now();
 flash('');render();
}
async function save(path,body,after){
 if(busy)return;
 busy=true;generation++;
 const controls=modal.querySelectorAll("button:enabled,input:enabled,select:enabled,textarea:enabled");
 const receiver=modal.querySelector('[name=receiver]')?.value;
 controls.forEach(b=>b.disabled=true);
 try{
   const result=await api(path,body);
   if(path==='/settings')cfg=result;
   else orders=[result,...orders.filter(o=>o.id!==result.id)];
   if(after==='new')change(0);else render();
   if(after==='close')modal.close();
   else {
     detail(result);
     const field=modal.querySelector('[name=receiver]');
     if(field&&receiver)field.value=receiver;
   }
   flash('');
 }catch(err){
   if(err.status===409){
     modal.close();
     try{await refreshOrders()}catch(ex){flash(ex.message)}
   }
   alert(err.message);
 }finally{busy=false;controls.forEach(b=>b.disabled=false)}
}
modal.oncancel=e=>{if(busy)e.preventDefault()};
function configFields(c){
 return '<label>Nama outlet<input name="outlet" required maxlength="60" value="'+safe(c.name)+'"></label>'+
 '<div class="flex fields"><label>Harga per kg (Rp)<input name="tariff" type="number" required min="1" max="10000000" value="'+c.tariff+'"></label>'+
 '<label>Per perjalanan (Rp)<input name="fee" type="number" min="0" max="10000000" required value="'+c.fee+'"></label></div>'+
 '<label>Durasi sejak ditimbang (jam)<input type="number" min="1" max="720" required name="hours" value="'+c.hours+'"></label>';
}
function values(v){
 return {name:v.outlet.value.trim(),tariff:+v.tariff.value,fee:+v.fee.value,hours:+v.hours.value};
}
$('settings').onclick=()=>{
 const version=cfg.version;
 show('Pengaturan outlet','Bilas','<form class="stack" id="config">'+configFields(cfg)+'<small>Perubahan hanya berlaku untuk pesanan baru. Ongkos jemput dan antar dihitung terpisah.</small><button class="btn">Simpan pengaturan</button></form>');
 $('config').onsubmit=e=>{e.preventDefault();save('/settings',{version,...values(e.target.elements)},'close')};
};
$('logout').onclick=async()=>{
 try{await api('/logout',{});location.reload()}catch(err){alert(err.message)}
};
async function start(){
 if(location.protocol==='file:')return;
 const {setup,loggedIn}=await api('/session');
 if(loggedIn){
   await refreshOrders();$('gate').hidden=true;$('shell').hidden=false;
   setInterval(()=>{
     if(!modal.open&&!busy&&!document.hidden)refreshOrders().catch(err=>flash(err.message));
   },30000);
   return;
 }
 const title=setup?'Siapkan outlet':'Masuk sebagai pemilik';
 $('gateTitle').textContent=title;
 $('gateInfo').textContent=setup?'Periksa tarif dan buat kata sandi pemilik untuk komputer ini.':'Masukkan kata sandi outlet untuk membuka dasbor.';
 const auth=$('auth');
 auth.hidden=false;
 auth.innerHTML=(setup?configFields({name:'Bilas',tariff:8000,fee:3000,hours:24}):'')+
   '<label>Kata sandi pemilik<input name="password" type="password" autocomplete="'+(setup?'new':'current')+'-password" minlength="10" maxlength="128" required placeholder="Minimal 10 karakter"></label>'+
   (setup?'<label>Ulangi kata sandi<input type="password" autocomplete="new-password" name="confirm" required></label>':'')+
   '<button class="btn">'+(setup?'Simpan dan buka dasbor':'Masuk')+'</button>';
 auth.onsubmit=async e=>{
   e.preventDefault();
   const v=auth.elements, password=v.password.value;
   if(setup&&password!==v.confirm.value){$('gateError').textContent='Kata sandi belum cocok.';return}
   auth.querySelector('button').disabled=true;
   try{
     await api(setup?'/setup':'/login',{password,...(setup?values(v):{})});
     location.reload();
   }catch(err){$('gateError').textContent=err.message;auth.querySelector('button').disabled=false}
 };
}
start().catch(err=>{$('gateError').textContent=err.message});
