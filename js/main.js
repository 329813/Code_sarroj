// Routes coming from Flask (defined in each template)
const __routes = (typeof window !== 'undefined' && window.FLASK_ROUTES) ? window.FLASK_ROUTES : {};
function appRoute(name, fallback){
  return __routes[name] || fallback;
}


// Theme toggle
(function initTheme(){
  const saved = localStorage.getItem('theme') || 'light';
  document.body.setAttribute('data-bs-theme', saved);
})();
document.getElementById('themeToggle')?.addEventListener('click', ()=>{
  const current = document.body.getAttribute('data-bs-theme') === 'dark' ? 'light' : 'dark';
  document.body.setAttribute('data-bs-theme', current);
  localStorage.setItem('theme', current);
});

// Select job and go to login
function selectJobAndApply(jobTitle){
  localStorage.setItem('selectedJob', jobTitle);
  Swal.fire({ title:'متابعة التقديم', text:`وظيفة: ${jobTitle}`, icon:'question', confirmButtonText:'حسناً' })
  .then(()=> location.href = appRoute('login', 'login.html'));
}

// Login (demo)
function handleLogin(e){
  e.preventDefault();
  const username = document.getElementById('username').value.trim();
  if(!username){ return false; }
  localStorage.setItem('username', username);
  Swal.fire({title:'تم تسجيل الدخول', icon:'success', timer:1200, showConfirmButton:false})
    .then(()=> location.href = appRoute('jobSeeker', 'job-seeker.html'));
  return false;
}

// In job-seeker: set selected job + dropzone
if (document.body.dataset.page === 'job-seeker'){
  const job = localStorage.getItem('selectedJob') || 'غير محدد';
  document.getElementById('selectedJob').textContent = job;

  const dz = document.getElementById('dropzone');
  const input = document.getElementById('cv');
  const info = document.getElementById('cvInfo');
  if(dz && input && info){
    dz.addEventListener('click', ()=> input.click());
    dz.addEventListener('dragover', e=>{ e.preventDefault(); dz.classList.add('opacity-75'); });
    dz.addEventListener('dragleave', ()=> dz.classList.remove('opacity-75'));
    dz.addEventListener('drop', e=>{
      e.preventDefault(); dz.classList.remove('opacity-75');
      if(e.dataTransfer.files?.[0]){
        input.files = e.dataTransfer.files;
        info.textContent = 'تم اختيار: ' + input.files[0].name;
      }
    });
    input.addEventListener('change', ()=>{
      if(input.files?.[0]) info.textContent = 'تم اختيار: ' + input.files[0].name;
    });
  }
}

// Handle apply
function handleApply(e){
  e.preventDefault();
  const age = Number(document.getElementById('age').value);
  const gpa = Number(document.getElementById('gpa').value);
  const username = localStorage.getItem('username') || 'متقدم';
  const job = localStorage.getItem('selectedJob') || 'غير محدد';
  const result = simpleAI(age, gpa);

  const app = { username, job, age, gpa, result, ts: Date.now() };
  const list = JSON.parse(localStorage.getItem('applications') || '[]');
  list.push(app);
  localStorage.setItem('applications', JSON.stringify(list));

  Swal.fire({title:'تم الإرسال', text:'سيتم مراجعة طلبك', icon:'success', timer:1400, showConfirmButton:false})
    .then(()=> location.href = appRoute('hr', 'hr.html'));
  return false;
}
