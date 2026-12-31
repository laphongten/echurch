'use strict';
// Progressive enhancement; server-owned filters and permissions remain authoritative.
const details = document.querySelector('.directory-filter-drawer');
if (details && typeof HTMLDialogElement !== 'undefined' && typeof HTMLDialogElement.prototype.showModal === 'function') {
    const form = details.closest('form');
    const panel = details.querySelector('.directory-filter-panel');
    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'secondary';
    trigger.textContent = '☷ Bộ lọc nâng cao';
    trigger.setAttribute('aria-haspopup', 'dialog');
    const dialog = document.createElement('dialog');
    dialog.className = 'member-filter-dialog';
    const heading = panel.querySelector('h2');
    heading.id = 'member-filter-heading';
    dialog.setAttribute('aria-labelledby', heading.id);
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'secondary member-filter-close';
    close.textContent = 'Đóng';
    close.addEventListener('click', () => dialog.close());
    panel.prepend(close);
    dialog.append(panel);
    details.replaceWith(trigger, dialog);
    trigger.addEventListener('click', () => { dialog.showModal(); close.focus(); });
    dialog.addEventListener('close', () => trigger.focus());
    // Search submits the same form even with drawer closed; selections are preserved.
    const age = panel.querySelector('.directory-age');
    if (age) {
        const min = age.querySelector('#age_min'), max = age.querySelector('#age_max');
        const ranges = document.createElement('div');
        ranges.className = 'directory-range';
        for (const [field, label, fallback] of [[min, 'Từ tuổi', 0], [max, 'Đến tuổi', 120]]) {
            const range = document.createElement('input');
            range.type = 'range'; range.min = '0'; range.max = '120';
            range.value = field.value === '' ? fallback : Math.min(Number(field.value), 120);
            range.setAttribute('aria-label', label);
            range.addEventListener('input', () => {
                field.value = range.value;
                if (min.value !== '' && max.value !== '' && Number(min.value) > Number(max.value)) {
                    (field === min ? max : min).value = field.value;
                    ranges.querySelectorAll('input').forEach((r, index) => { r.value = [min.value, max.value][index]; });
                }
            });
            field.addEventListener('input', () => { range.value = field.value === '' ? fallback : Math.min(Number(field.value),120); });
            ranges.append(range);
        }
        age.after(ranges);
    }
}
// Changing quarter clears an incompatible month; exact values are still validated by Django.
for (const control of document.querySelectorAll('.member-stat-period')) {
    const quarter = control.querySelector('select[name$="quarter"]');
    const month = control.querySelector('select[name$="month"]');
    if (!quarter || !month) continue;
    quarter.addEventListener('change', () => {
        if (Number(quarter.value) && Number(month.value) && Math.ceil(Number(month.value) / 3) !== Number(quarter.value)) month.value = '0';
    });
    month.addEventListener('change', () => {
        if (Number(quarter.value) && Number(month.value) && Math.ceil(Number(month.value) / 3) !== Number(quarter.value)) quarter.value = '0';
    });
}

// Catalogue age presets write the existing numeric filter fields.
document.addEventListener("change", function(event) {
  if(event.target.id !== "age_preset") return;
  const bounds = event.target.value.split(":");
  document.getElementById("age_min").value = bounds[0] || "";
  document.getElementById("age_max").value = bounds[1] || "";
});

// Real, permission-scoped name lookup for the baptism workflow.
(function(){
  const search=document.getElementById("member-search"), matches=document.getElementById("member-matches"), selected=document.getElementById("id_person");
  if(!search || !matches || !selected || search.readOnly) return;
  let timer, request;
  search.addEventListener("input",function(){
    selected.value=""; matches.replaceChildren(); clearTimeout(timer);
    if(request) request.abort();
    if(search.value.trim().length<2) return;
    timer=setTimeout(async function(){
      request=new AbortController();
      const query=search.value.trim();
      try{
        const response=await fetch(search.dataset.lookup+"?"+new URLSearchParams({q:query}),{signal:request.signal,headers:{"Accept":"application/json"}});
        if(!response.ok) throw new Error("lookup");
        const result=await response.json();
        if(search.value.trim()!==query) return;
        matches.replaceChildren();
        for(const person of result.people){
          const button=document.createElement("button");
          button.type="button"; button.className="secondary"; button.textContent=person.name+" · "+person.code;
          button.addEventListener("click",()=>{selected.value=person.id; search.value=button.textContent; matches.replaceChildren();});
          matches.append(button);
        }
        if(!result.people.length) matches.textContent="Không tìm thấy tín hữu.";
      } catch(error){if(error.name!=="AbortError") matches.textContent="Không thể tìm kiếm. Vui lòng thử lại.";}
    },250);
  });
})();

// Progressive multi-person roster and permission-scoped name lookup.
function initializeMemberLookup(root=document){
  for(const box of root.querySelectorAll("[data-member-lookup]")){
    if(box.dataset.ready) continue;
    box.dataset.ready="true";
    const input=box.querySelector("input"), selected=document.getElementById(box.dataset.target), results=box.querySelector("[data-results]"), inherited=box.querySelector("[data-inherited]");
    if(!input||!selected||input.readOnly) continue;
    let timer, request, serial=0;
    input.addEventListener("input",()=>{
      selected.value=""; results.replaceChildren(); if(inherited) inherited.textContent="";
      clearTimeout(timer); if(request)request.abort(); const seq=++serial, query=input.value.trim();
      if(query.length<2)return;
      timer=setTimeout(async()=>{
        request=new AbortController();
        try{
          const response=await fetch(box.dataset.url+"?"+new URLSearchParams({q:query}),{signal:request.signal,headers:{"Accept":"application/json"}});
          if(!response.ok)throw Error("lookup");
          const data=await response.json(); if(seq!==serial)return;
          for(const person of data.people){
            const btn=document.createElement("button");btn.type="button";btn.className="secondary";
            btn.textContent=person.name+" · "+person.code;
            btn.addEventListener("click",()=>{selected.value=person.id;input.value=btn.textContent;results.replaceChildren();
              if(inherited)inherited.textContent=[person.family,person.address,person.branch].filter(Boolean).join(" · ");});
            results.append(btn);
          }
          if(!data.people.length)results.textContent="Không tìm thấy hồ sơ phù hợp.";
        }catch(error){if(error.name!=="AbortError"&&seq===serial)results.textContent="Không thể tìm kiếm. Vui lòng thử lại.";}
      },250);
    });
  }
}
initializeMemberLookup();
const prayerAdd=document.getElementById("prayer-add");
if(prayerAdd){
  const total=document.getElementById("id_people-TOTAL_FORMS"), list=document.getElementById("prayer-roster"), template=document.getElementById("prayer-empty");
  prayerAdd.addEventListener("click",()=>{
    const n=Number(total.value);if(n>=30)return;
    const wrapper=document.createElement("template");wrapper.innerHTML=template.innerHTML.replaceAll("__prefix__",String(n));
    list.append(wrapper.content);total.value=n+1;initializeMemberLookup(list);
  });
  list.addEventListener("click",event=>{
    const button=event.target.closest("[data-remove-prayer]");if(!button)return;
    const card=button.closest(".prayer-card");
    if(card===list.lastElementChild&&Number(total.value)>1){card.remove();total.value=Number(total.value)-1;}
  });
}

// Display preferences are presentation only; the backend independently checks columns and export permissions.
(function(){
  const table=document.getElementById("directory-table"), options=document.getElementById("column-options");
  if(!table||!options||!table.dataset.prefKey)return;
  const key=table.dataset.prefKey+":columns";
  let hidden=[];try{const saved=JSON.parse(localStorage.getItem(key)||"[]");if(Array.isArray(saved))hidden=saved;}catch{}
  for(const [index,head] of Array.from(table.tHead.rows[0].cells).entries()){
    const col=head.dataset.column;if(!col)continue;
    const label=document.createElement("label"),cb=document.createElement("input");
    cb.type="checkbox";cb.checked=!hidden.includes(col);
    function apply(){for(const row of table.rows){if(row.cells.length===table.tHead.rows[0].cells.length)row.cells[index].hidden=!cb.checked;}}
    cb.addEventListener("change",()=>{hidden=hidden.filter(v=>v!==col);if(!cb.checked)hidden.push(col);try{localStorage.setItem(key,JSON.stringify(hidden));}catch{}apply();});
    label.append(cb,document.createTextNode(" "+head.textContent));options.append(label);apply();
  }
})();
