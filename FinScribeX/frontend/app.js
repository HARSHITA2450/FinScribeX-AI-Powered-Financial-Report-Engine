const API = 'http://127.0.0.1:8000';
const form = document.getElementById('reportForm');
const fileInput = document.getElementById('file');
const fileName = document.getElementById('fileName');
const statusBox = document.getElementById('status');
const submitBtn = document.getElementById('submitBtn');
fileInput.addEventListener('change', () => fileName.textContent = fileInput.files[0]?.name || 'Choose a CSV file');
const money = (v, currency) => v === null || v === undefined ? 'N/A' : `${Number(v).toLocaleString(undefined,{maximumFractionDigits:2})} ${currency}`;

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!fileInput.files.length) return;
  const data = new FormData(form);
  statusBox.textContent = 'Running the agents. This can take a little while when Gemini is enabled…';
  submitBtn.disabled = true;
  try {
    const response = await fetch(`${API}/api/reports/upload`, { method: 'POST', body: data });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || 'Report generation failed');
    render(result);
    statusBox.textContent = 'Report generated successfully.';
  } catch (error) {
    statusBox.textContent = `Error: ${error.message}. Confirm that the FastAPI backend is running at ${API}.`;
  } finally { submitBtn.disabled = false; }
});

function render(report) {
  const a = report.analysis;
  document.getElementById('results').classList.remove('hidden');
  document.getElementById('kpis').innerHTML = [
    ['Total actual',money(a.total_actual,a.currency)],['Total budget',money(a.total_budget,a.currency)],
    ['Total variance',money(a.total_variance,a.currency)],['EBITDA',money(a.ebitda,a.currency)]
  ].map(([k,v])=>`<div class="kpi"><span>${k}</span><strong>${v}</strong></div>`).join('');
  document.getElementById('narrative').textContent = report.narrative;
  document.getElementById('rows').innerHTML = a.table.map(r=>`<tr><td>${escapeHtml(r.category)}</td><td>${money(r.actual,r.currency)}</td><td>${money(r.budget,r.currency)}</td><td>${money(r.variance,r.currency)}</td><td>${r.variance_pct===null?'N/A':r.variance_pct.toFixed(2)+'%'}</td></tr>`).join('');
  document.getElementById('logs').innerHTML = report.agent_log.map(x=>`<li>${escapeHtml(x)}</li>`).join('');
  document.getElementById('review').textContent = `Compliance review: ${report.review.status} — ${report.review.message}`;
  document.getElementById('download').href = `${API}/api/reports/${report.report_id}/pptx`;
  document.getElementById('results').scrollIntoView({behavior:'smooth'});
}
function escapeHtml(value){return String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
