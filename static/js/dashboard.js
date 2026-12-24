function renderBarChart(canvasId, labels, values, labelText, color) {
  const el = document.getElementById(canvasId);
  if (!el || !labels || labels.length === 0 || typeof Chart === "undefined") return;
  new Chart(el, {
    type: "bar",
    data: { labels, datasets: [{ label: labelText, data: values, backgroundColor: color || "rgba(79,70,229,0.82)", borderRadius: 6 }] },
    options: { responsive: true, maintainAspectRatio: false, indexAxis: "y", plugins: { legend: { display: false } }, scales: { x: { beginAtZero: true } } },
  });
}

function renderDoughnutChart(canvasId, labels, values) {
  const el = document.getElementById(canvasId);
  if (!el || !labels || labels.length === 0 || typeof Chart === "undefined") return;
  new Chart(el, {
    type: "doughnut",
    data: { labels, datasets: [{ data: values, backgroundColor: ["#4f46e5","#0ea5e9","#10b981","#f59e0b","#ec4899","#8b5cf6","#64748b"], borderWidth: 2, borderColor: "#fff" }] },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom" } } },
  });
}

function renderSkillGapChart(canvasId, labels, studentLevels, requiredLevels) {
  const el = document.getElementById(canvasId);
  if (!el || !labels || labels.length === 0 || typeof Chart === "undefined") return;
  new Chart(el, {
    type: "bar",
    data: {
      labels,
      datasets: [
        { label: "Your Level", data: studentLevels, backgroundColor: "rgba(16,185,129,0.8)", borderRadius: 4 },
        { label: "Required Level", data: requiredLevels, backgroundColor: "rgba(79,70,229,0.35)", borderColor: "#4f46e5", borderWidth: 1, borderRadius: 4 },
      ],
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      scales: { y: { beginAtZero: true, max: 3, ticks: { stepSize: 1, callback: (v) => ({0:"None",1:"Beginner",2:"Intermediate",3:"Advanced"}[v]||v) } } },
    },
  });
}
