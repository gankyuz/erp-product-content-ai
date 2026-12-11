// Review queue keyboard shortcuts (ADR 0005) and HTMX response handling.
// A approve (or, for an item with errors, say why not: RN-11), E edit, R reject (opens the reason list), J next, K previous,
// Esc cancel, Ctrl+Enter save the edit. Keys are ignored while typing.
(function () {
  "use strict";

  if (window.htmx) {
    // 409 (refused decision), 422 (edit with errors, reject without reason or a
    // value the queue does not know), 404 and 500 come back as Portuguese pages
    // (T17) to show in #item; other errors are not swapped in.
    htmx.config.responseHandling = [
      { code: "204", swap: false },
      { code: "[23]..", swap: true },
      { code: "404|409|422|500", swap: true, error: false },
      { code: "[45]..", swap: false, error: true },
    ];
  }

  function typing(target) {
    return target && (target.isContentEditable ||
      ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
  }

  function showAlert(text) {
    const item = document.getElementById("item");
    if (!item) return;
    let alert = item.querySelector(":scope > .alert");
    if (!alert) {
      alert = document.createElement("p");
      alert.className = "alert";
      alert.setAttribute("role", "alert");
      item.prepend(alert);
    }
    alert.textContent = text;
  }

  function act(key) {
    const el = document.querySelector('#item [data-key="' + key + '"]');
    if (!el) return false;
    if (el.dataset.blocked) {
      // RN-11: an item with errors is not approved; say why instead.
      showAlert(el.dataset.blocked);
    } else if (el.tagName === "DETAILS") {
      el.open = true;
      const select = el.querySelector("select");
      if (select) select.focus();
    } else {
      el.click();
    }
    return true;
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      const form = document.getElementById("edit-form");
      if (form) {
        event.preventDefault();
        form.requestSubmit();
      }
      return;
    }
    if (event.key === "Escape") {
      const open = document.querySelector("#item details[open]");
      if (open) {
        open.open = false;
        if (document.activeElement) document.activeElement.blur();
      } else {
        act("escape");
      }
      return;
    }
    if (event.ctrlKey || event.metaKey || event.altKey || typing(event.target)) return;
    const key = event.key.toLowerCase();
    if (["a", "e", "r", "j", "k"].includes(key) && act(key)) event.preventDefault();
  });

  // After a swap, start the edit with the title field focused.
  document.body.addEventListener("htmx:afterSwap", function () {
    const title = document.querySelector('#edit-form [name="title"]');
    if (title) title.focus();
  });
})();
