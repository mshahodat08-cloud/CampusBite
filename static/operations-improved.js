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
