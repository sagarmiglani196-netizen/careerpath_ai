document.addEventListener("DOMContentLoaded", () => {
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
  document.querySelectorAll(".roadmap-progress-form").forEach((form) => {
    const statusEl = form.querySelector(".progress-status");
    const pctEl = form.querySelector(".progress-percent");
    const pctLabel = form.querySelector(".percent-display");
    const feedback = form.querySelector(".save-feedback");

    if (pctEl && pctLabel) pctEl.addEventListener("input", () => (pctLabel.textContent = `${pctEl.value}%`));
    if (statusEl && pctEl && pctLabel) {
      statusEl.addEventListener("change", () => {
        if (statusEl.value === "completed") { pctEl.value = 100; pctLabel.textContent = "100%"; }
        else if (statusEl.value === "not_started") { pctEl.value = 0; pctLabel.textContent = "0%"; }
      });
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const notesEl = form.querySelector(".progress-notes");
      const resEl = form.querySelector(".progress-resource");
      const resp = await fetch("/api/progress/update", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
        body: JSON.stringify({
          skill_id: Number(form.dataset.skillId),
          status: statusEl.value,
          percent_complete: Number(pctEl.value),
          notes: notesEl ? notesEl.value : "",
          resource_id: resEl ? resEl.value : null,
        }),
      });
      const data = await resp.json();
      if (feedback) {
        feedback.textContent = resp.ok && data.ok ? "Saved!" : (data.error || "Save failed");
        feedback.className = `save-feedback small ms-2 ${resp.ok && data.ok ? "text-success" : "text-danger"}`;
        if (resp.ok && data.ok) setTimeout(() => (feedback.textContent = ""), 2000);
      }
    });
  });
});
