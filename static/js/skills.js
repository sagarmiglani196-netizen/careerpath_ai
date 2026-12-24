document.addEventListener("DOMContentLoaded", () => {
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
  const addForm = document.getElementById("addSkillForm");
  const skillsList = document.getElementById("studentSkillsList");
  const skillCount = document.getElementById("skillCountBadge");

  function refreshCount() {
    if (!skillsList || !skillCount) return;
    const count = skillsList.querySelectorAll("[data-skill-id]").length;
    skillCount.textContent = `${count} skill${count === 1 ? "" : "s"}`;
  }

  function renderSkillChip(skill) {
    const existing = skillsList.querySelector(`[data-skill-id="${skill.id}"]`);
    if (existing) { existing.querySelector(".skill-level").textContent = skill.proficiency; return; }
    document.getElementById("noSkillsNotice")?.remove();
    const wrapper = document.createElement("span");
    wrapper.className = "skill-chip";
    wrapper.setAttribute("data-skill-id", skill.id);
    wrapper.innerHTML = `<span>${skill.name}</span><span class="badge bg-white text-dark border text-capitalize skill-level">${skill.proficiency}</span><button type="button" class="btn-close remove-skill-btn" style="font-size:0.65rem;" aria-label="Remove" data-skill-id="${skill.id}"></button>`;
    skillsList.appendChild(wrapper);
  }

  if (addForm && skillsList) {
    addForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const skillId = document.getElementById("skillSelect").value;
      const proficiency = document.getElementById("proficiencySelect").value;
      if (!skillId) return;
      const resp = await fetch("/api/student/skills", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
        body: JSON.stringify({ skill_id: Number(skillId), proficiency }),
      });
      const data = await resp.json();
      if (resp.ok && data.ok) { renderSkillChip(data.skill); refreshCount(); }
      else { alert(data.error || "Could not save skill."); }
    });

    skillsList.addEventListener("click", async (e) => {
      const btn = e.target.closest(".remove-skill-btn");
      if (!btn) return;
      const resp = await fetch(`/api/student/skills/${btn.getAttribute("data-skill-id")}`, {
        method: "DELETE", headers: { "X-CSRFToken": csrfToken },
      });
      if (resp.ok) { btn.closest("[data-skill-id]")?.remove(); refreshCount(); }
    });
  }
});
