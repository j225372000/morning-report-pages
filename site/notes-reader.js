/* No network, storage, tracking, or external libraries. Responses stay in the page. */
(function () {
  "use strict";
  function composeReflection(questions, answers) {
    return questions.map((q, index) => q + "\n" + String(answers[index] || "").trim()).join("\n\n");
  }
  if (typeof module !== "undefined" && module.exports) module.exports = { composeReflection };
  if (typeof document === "undefined") return;
  for (const card of document.querySelectorAll("[data-reflection]")) {
    const button = card.querySelector("[data-copy]");
    const fields = Array.from(card.querySelectorAll(".nv-question textarea"));
    const status = card.querySelector(".nv-feedback");
    const fallback = card.querySelector(".nv-copy-fallback");
    if (!button || !status || !fallback) continue;
    button.hidden = false;
    button.addEventListener("click", async function () {
      const value = composeReflection(fields.map(f => f.getAttribute("aria-label")), fields.map(f => f.value));
      fallback.hidden = true;
      fallback.value = "";
      if (!fields.some(f => f.value.trim())) {
        status.textContent = "請先填寫至少一項反思。";
        return;
      }
      try {
        if (!navigator.clipboard || !navigator.clipboard.writeText) throw new Error("clipboard unavailable");
        await navigator.clipboard.writeText(value);
        status.textContent = "已複製反思紀錄。";
      } catch (_) {
        fallback.value = value;
        fallback.hidden = false;
        fallback.focus();
        fallback.select();
        status.textContent = "無法自動複製，請手動選取下方紀錄並複製。";
      }
    });
    for (const field of fields) field.addEventListener("input", () => {
      status.textContent = "";
      fallback.hidden = true;
      fallback.value = "";
    });
  }
}());
