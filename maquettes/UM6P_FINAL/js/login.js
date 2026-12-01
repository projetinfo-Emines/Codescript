document.getElementById('togglePwd').onclick=()=>{let p=document.getElementById('pwd');p.type=p.type==='password'?'text':'password'};
document.getElementById('login').onsubmit=e=>{e.preventDefault();if(e.currentTarget.reportValidity()){sessionStorage.setItem('um6p_demo','true');location.href='dashboard.html'}};
for(const id of ['forgot','support'])document.getElementById(id).onclick=e=>{e.preventDefault();document.getElementById('loginError').textContent='Fonction non connectée : prototype de démonstration.'};
