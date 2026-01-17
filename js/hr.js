
function renderHR(){
  const body = document.getElementById('hrTableBody');
  const list = JSON.parse(localStorage.getItem('applications') || '[]').sort((a,b)=> b.ts - a.ts);
  body.innerHTML = '';
  list.forEach((app, idx)=>{
    const badge = app.result.includes('مستوفي') ? '<span class="badge bg-success">مستوفي</span>' : '<span class="badge bg-danger">غير مستوفي</span>';
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${app.username}</td>
      <td>${app.job}</td>
      <td>${app.age}</td>
      <td>${app.gpa}</td>
      <td>${badge}</td>
      <td class="text-nowrap">
        <button class="btn btn-sm btn-outline-success me-1" onclick="notifyCandidate(${idx}, true)">إشعار مقابلة</button>
        <button class="btn btn-sm btn-outline-danger" onclick="notifyCandidate(${idx}, false)">إشعار رفض</button>
      </td>
    `;
    body.appendChild(tr);
  });
}

function notifyCandidate(index, accepted){
  const list = JSON.parse(localStorage.getItem('applications') || '[]');
  const app = list[index];
  if(!app) return;
  const title = accepted ? 'تم تحديد موعد مقابلة' : 'تم الإشعار بعدم الاستيفاء';
  const text = accepted ? `مرحبًا ${app.username}، تم قبولك مبدئيًا لوظيفة "${app.job}".` : `نعتذر ${app.username}، لم تستوفِ الشروط.`;
  Swal.fire({ title, text, icon: accepted ? 'success' : 'warning' });
}

function clearApps(){
  Swal.fire({
    title: 'مسح جميع الطلبات؟',
    text: 'لا يمكن التراجع بعد المسح.',
    icon: 'warning', showCancelButton: true, confirmButtonText: 'نعم، امسح'
  }).then((res)=>{
    if(res.isConfirmed){
      localStorage.removeItem('applications');
      renderHR();
      Swal.fire('تم المسح', '', 'success');
    }
  });
}

document.addEventListener('DOMContentLoaded', renderHR);
