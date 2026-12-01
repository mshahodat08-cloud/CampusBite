/* Optional client-side search; forms still submit normally to role-checked Flask routes. */
document.addEventListener('DOMContentLoaded',function(){
 const search=document.getElementById('order-search');
 const status=document.getElementById('order-filter');
 const rows=[...document.querySelectorAll('.ops-order-row')];
 function filterOrders(){
  const term=(search?.value||'').trim().toLocaleLowerCase();
  const selected=status?.value||'';
  rows.forEach(row=>{row.hidden=!!((term&&!row.textContent.toLocaleLowerCase().includes(term))||(selected&&row.dataset.status!==selected));});
 }
 search?.addEventListener('input',filterOrders);
 status?.addEventListener('change',filterOrders);
 const menuSearch=document.getElementById('menu-search');
 const productForms=[...document.querySelectorAll('.product-form')];
 menuSearch?.addEventListener('input',function(){
  const q=this.value.trim().toLocaleLowerCase();
  productForms.forEach(form=>{form.hidden=!!(q&&!form.textContent.toLocaleLowerCase().includes(q));});
 });
 const buttons=[...document.querySelectorAll('.ops-save')];
 buttons.forEach(btn=>{btn.addEventListener('click',function(){const form=this.form;if(form&&form.checkValidity())this.textContent='Saving…';});});
});

// Staff-only alert stream and live preparation timer; no browser push permission.
document.addEventListener('DOMContentLoaded',()=>{
  if(!document.getElementById('new-alerts'))return;
  const status=document.getElementById('new-order-alert-count');
  const enable=document.getElementById('enable-order-alerts');
  const timers=document.getElementById('ops-timer-grid');
  let latest=null,beep=false,audioCtx=null;
  enable?.addEventListener('click',()=>{
    beep=!beep;enable.textContent=beep?'Sound alerts ON':'Enable sound alerts';
    if(beep && (window.AudioContext||window.webkitAudioContext)){
      audioCtx=audioCtx||new (window.AudioContext||window.webkitAudioContext)();
      audioCtx.resume().catch(()=>{});
    }
  });
  function sound(){
    if(!beep||!audioCtx)return;
    const oscillator=audioCtx.createOscillator(),gain=audioCtx.createGain();
    oscillator.type='sine';oscillator.frequency.value=760;
    gain.gain.setValueAtTime(.08,audioCtx.currentTime);
    gain.gain.exponentialRampToValueAtTime(.001,audioCtx.currentTime+.18);
    oscillator.connect(gain).connect(audioCtx.destination);
    oscillator.start();oscillator.stop(audioCtx.currentTime+.18);
  }
  async function pollOrders(){
    try{
      const q=latest===null?'0':String(latest);
      const response=await fetch('/staff/api/order-alerts?after='+encodeURIComponent(q),{cache:'no-store'});
      if(!response.ok)return;
      const data=await response.json();
      if(latest!==null && data.orders.length){
        const n=data.orders.length;
        status.textContent=n+' new order'+(n>1?'s':'')+' received! Refresh the order queue to act on them.';
        sound();
      }else if(latest===null){
        status.textContent='Alerts active · New orders checked every 10 seconds.';
      }
      latest=Math.max(latest||0,data.latest_id||0);
    }catch(err){status.textContent='Cannot check orders. Check connection and reload.';}
  }
  function node(tag,value){const el=document.createElement(tag);el.textContent=String(value);return el;}
  async function pollTimers(){
    if(!timers)return;
    try{
      const response=await fetch('/staff/api/preparation',{cache:'no-store'});
      if(!response.ok)return;
      const data=await response.json();timers.replaceChildren();
      if(!data.orders.length){timers.append(node('p','No active orders.'));return;}
      data.orders.forEach(o=>{
        const card=document.createElement('article');card.className='ops-mini-card';
        card.append(node('strong',o.code),node('span',o.status),
          node('b',o.elapsed_minutes===null?'Not started':o.elapsed_minutes+' min'));
        if(o.late){const late=node('span','Over 15 min');late.className='ops-alert';card.append(late);}
        timers.append(card);
      });
    }catch(err){}
  }
  pollOrders();pollTimers();
  window.setInterval(()=>{if(!document.hidden)pollOrders()},10000);
  window.setInterval(()=>{if(!document.hidden)pollTimers()},15000);
});

// Optional browser camera scanning for pickup QR, with manual entry fallback.
document.addEventListener('DOMContentLoaded',()=>{
 document.querySelectorAll('.scan-pickup-qr').forEach(button=>button.addEventListener('click',async()=>{
  const field=button.closest('form')?.querySelector('[name="pickup_code"]');
  if(!field)return;
  if(!('BarcodeDetector' in window)||!navigator.mediaDevices?.getUserMedia){
   field.focus();alert('Camera scanning is unavailable in this browser. Decode the QR using a device scanner and paste the resulting token here.');return;
  }
  const modal=document.createElement('dialog');modal.className='ops-scanner-dialog';
  const title=document.createElement('h3');title.textContent='Scan student pickup QR';
  const video=document.createElement('video');video.autoplay=true;video.playsInline=true;video.muted=true;
  const info=document.createElement('p');info.textContent='Point camera at the student QR. The pickup is not confirmed until you press Save status.';
  const close=document.createElement('button');close.type='button';close.textContent='Cancel';
  modal.append(title,video,info,close);document.body.append(modal);
  let stream=null,active=true;
  function end(){active=false;stream?.getTracks().forEach(t=>t.stop());modal.close();modal.remove();}
  close.addEventListener('click',end);modal.addEventListener('cancel',e=>{e.preventDefault();end()});
  try{
   stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:'environment'},audio:false});
   video.srcObject=stream;modal.showModal();
   const detector=new BarcodeDetector({formats:['qr_code']});
   async function frame(){
    if(!active)return;
    try{
      const detected=await detector.detect(video);
      if(detected.length){field.value=detected[0].rawValue;end();field.focus();return;}
    }catch(_){}
    if(active)setTimeout(frame,250);
   }
   frame();
  }catch(_){end();field.focus();alert('Camera could not start. You can paste the QR token or use the private lookup code.');}
 }));
});
