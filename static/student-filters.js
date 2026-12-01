/* Progressive enhancement to existing Full Menu. Does not replace any cards, food images or hero. */
document.addEventListener('DOMContentLoaded',()=>{
 const input=document.getElementById('foodSearch');
 const category=document.getElementById('categoryFilter');
 const grid=document.getElementById('moreGrid');
 const tools=document.querySelector('.menu-more-tools');
 if(!input||!category||!grid||!tools||!window.CB_CONFIG)return;
 const catalog=window.CB_CONFIG.menu||[];
 const map=new Map(catalog.map(m=>[String(m.name).toLocaleLowerCase(),m]));
 const bar=document.createElement('div');bar.className='cb-filterbar';
 const label=(name,control)=>{const l=document.createElement('label');l.textContent=name;l.append(control);bar.append(l);return control};
 const budget=document.createElement('select');
 budget.innerHTML='<option value="0">Any budget</option><option value="15000">Up to 15,000 UZS</option><option value="20000">Up to 20,000 UZS</option><option value="30000">Up to 30,000 UZS</option><option value="40000">Up to 40,000 UZS</option>';
 label('Budget-friendly meals',budget);
 const diet=document.createElement('select');
 diet.innerHTML='<option value="">All meal types</option><option value="vegetarian">Vegetarian</option><option value="vegan">Vegan</option><option value="halal">Halal tagged</option>';
 label('Diet preference',diet);
 const available=document.createElement('select');
 available.innerHTML='<option value="">All items</option><option value="yes">Available only</option>';
 label('Availability',available);
 const allergen=document.createElement('input');allergen.type='search';allergen.placeholder='e.g. milk';allergen.maxLength=40;
 label('Exclude allergen',allergen);
 const note=document.createElement('span');note.className='cb-filter-note';bar.append(note);
 tools.after(bar);
 function accepts(m,query,cat){
   if(!m)return false;
   const terms=[m.name,m.description,m.category,(m.ingredients||''),...(m.tags||[])].join(' ').toLocaleLowerCase();
   if(query&&!terms.includes(query))return false;
   if(cat&&cat!=='All'&&m.category!==cat)return false;
   if(budget.value&&Number(m.price)>Number(budget.value))return false;
   if(available.value==='yes'&&!m.available)return false;
   if(diet.value){
     const flags=[...(m.diet||[]),...(m.tags||[])].map(x=>String(x).toLocaleLowerCase());
     if(!flags.includes(diet.value))return false;
   }
   if(allergen.value.trim()){
     const needle=allergen.value.trim().toLocaleLowerCase();
     if((m.allergens||[]).some(a=>String(a).toLocaleLowerCase().includes(needle)))return false;
   }
   return true;
 }
 function update(){
   const q=input.value.trim().toLocaleLowerCase(),cat=category.value;
   let showing=0;
   grid.querySelectorAll('.small-product').forEach(card=>{
     const meal=map.get(card.dataset.name.toLocaleLowerCase());
     const match=accepts(meal,q,cat);card.hidden=!match;
     if(match)showing++;
   });
   // Featured cards are left untouched until a user actively requests filtering.
   const active=!!(q||cat!=='All'||budget.value!=='0'||diet.value||available.value||allergen.value.trim());
   document.querySelectorAll('#foodList .product').forEach(card=>{
      const meal=catalog.find(x=>x.id===Number(card.dataset.itemId));
      card.hidden=active&&!accepts(meal,q,cat);
   });
   note.textContent=showing+' other meals match your filters. Allergen data is demo-only; confirm with kitchen Staff.';
 }
 const events=[input,category,budget,diet,available,allergen];
 events.forEach(el=>{el.addEventListener('input',()=>queueMicrotask(update));el.addEventListener('change',()=>queueMicrotask(update))});
 update();
});
