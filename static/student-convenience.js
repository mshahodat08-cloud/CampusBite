/* Account-only convenience functions. No change to approved homepage rendering. */
document.addEventListener('DOMContentLoaded',()=>{
 const profile=document.querySelector('[data-student-id]');
 if(!profile)return;
 const studentId=profile.dataset.studentId;
 const key='aut-campusbite-v2-'+studentId;
 const csrf=document.querySelector('input[name="csrf_token"]')?.value||'';
 let toast=document.getElementById('student-action-notice');
 if(!toast){toast=document.createElement('p');toast.id='student-action-notice';toast.setAttribute('role','status');toast.style.cssText='color:#800638;font-weight:700';profile.prepend(toast);}
 function notify(msg){toast.textContent=msg;}
 document.querySelectorAll('[data-reorder]').forEach(btn=>btn.addEventListener('click',async()=>{
   btn.disabled=true;
   try{
     const r=await fetch('/api/student/orders/'+encodeURIComponent(btn.dataset.reorder)+'/reorder',{cache:'no-store'});
     const data=await r.json();if(!r.ok)throw Error(data.error||'Could not reorder.');
     let saved={};try{saved=JSON.parse(localStorage.getItem(key)||'{}')}catch(_){}
     const cart={...(saved.cart||{})};
     for(const i of data.items){cart[i.id]=Math.min(8,(Number(cart[i.id])||0)+i.qty);}
     saved.cart=cart;localStorage.setItem(key,JSON.stringify(saved));
     const skipped=data.skipped.length?' Unavailable: '+data.skipped.join(', '):'';
     notify('Cart updated with current available meals and prices.'+skipped+' Please review before checkout.');
     if(data.items.length)window.location.assign('/#menu');
   }catch(err){notify(err.message)}finally{btn.disabled=false}
 }));
 const sel=document.getElementById('studentHelpOrder');
 const form=document.getElementById('studentHelpForm');
 sel?.addEventListener('change',()=>{form.action='/student/orders/'+encodeURIComponent(sel.value)+'/help'});
 document.querySelectorAll('[data-help-code]').forEach(a=>a.addEventListener('click',()=>{
   const option=[...sel.options].find(o=>o.textContent.trim()===a.dataset.helpCode);
   if(option){sel.value=option.value;form.action='/student/orders/'+option.value+'/help';}
 }));
 const dialog=document.createElement('dialog');dialog.className='cb-qr-dialog';
 const heading=document.createElement('h2');heading.textContent='Pickup QR code';
 const img=document.createElement('img');img.alt='Time-limited pickup QR code';
 const p=document.createElement('p');p.textContent='Show this code to Staff at the counter. Valid for 10 minutes while your order is Ready. If it expires, request another QR.';
 const close=document.createElement('button');close.type='button';close.textContent='Close';close.addEventListener('click',()=>{dialog.close();img.removeAttribute('src');});
 dialog.append(heading,img,p,close);document.body.append(dialog);
 document.querySelectorAll('[data-show-qr]').forEach(btn=>btn.addEventListener('click',()=>{
    img.src='/api/student/orders/'+encodeURIComponent(btn.dataset.showQr)+'/qr?nonce='+Date.now();
    dialog.showModal();
 }));
 const rows=new Map([...document.querySelectorAll('[data-student-order]')].map(x=>[Number(x.dataset.studentOrder),x]));
 let isPolling=false;
 async function update(){
  if(isPolling||document.hidden)return;isPolling=true;
  try{
   const res=await fetch('/api/student/orders',{cache:'no-store'});
   if(!res.ok)return;
   const data=await res.json();
   for(const order of data.orders){
    const card=rows.get(order.id);if(!card)continue;
    const badge=card.querySelector('[data-live-status]');
    if(badge&&badge.textContent.trim()!==order.status){
      badge.textContent=order.status;
      badge.className='status-chip state-'+order.status.toLowerCase();
      if(order.status==='Ready'&&!card.querySelector('[data-show-qr]')&&['paid','demo_paid','credit_approved'].includes(order.payment_state)){
        const actions=card.querySelector('.student-order-actions');
        const button=document.createElement('button');button.type='button';button.className='profile-btn';
        button.textContent='Show pickup QR';button.dataset.showQr=order.id;
        button.addEventListener('click',()=>{img.src='/api/student/orders/'+order.id+'/qr?nonce='+Date.now();dialog.showModal();});
        actions?.append(button);
      }
      notify(order.order_code+' updated: '+order.status);
    }
    const eta=card.querySelector('[data-estimate]');
    if(eta)eta.textContent=(order.status==='Ready'||order.status==='Collected')?'No waiting — '+order.status:
       'Estimated wait: '+order.estimate_minutes.join('–')+' min (approx.)';
   }
  }catch(_e){}finally{isPolling=false}
 }
 update();setInterval(update,12000);
});
