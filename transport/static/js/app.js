// Small bits of behaviour. Everything still works with JS off,
// the server does all the real checks.

document.addEventListener("DOMContentLoaded", function () {

  // Disable submit buttons once clicked (the server also ignores double submits).
  document.querySelectorAll("form[data-once]").forEach(function (form) {
    form.addEventListener("submit", function () {
      form.querySelectorAll("button[type=submit]").forEach(function (b) {
        b.disabled = true;
        b.classList.add("is-busy");
        if (b.dataset.busy) b.textContent = b.dataset.busy;
      });
    });
  });

  // Confirm dangerous actions
  document.querySelectorAll("[data-confirm]").forEach(function (el) {
    el.addEventListener("submit", function (e) {
      if (!window.confirm(el.dataset.confirm)) e.preventDefault();
    });
  });

  // Route picker: highlight the chosen route, reset stop when route changes
  document.querySelectorAll(".route-option input[name=route_id]").forEach(function (radio) {
    radio.addEventListener("change", function () {
      document.querySelectorAll(".route-option").forEach(function (box) {
        var mine = box.contains(radio);
        box.classList.toggle("selected", mine);
        box.querySelectorAll("input[name=stop_id]").forEach(function (s) {
          s.disabled = !mine;
          if (!mine) s.checked = false;
        });
      });
      var first = radio.closest(".route-option").querySelector("input[name=stop_id]");
      var picked = radio.closest(".route-option").querySelector("input[name=stop_id]:checked");
      if (first && !picked) first.checked = true;
    });
  });

  // Payment method tabs
  document.querySelectorAll(".tabs button").forEach(function (tab) {
    tab.addEventListener("click", function () {
      var group = tab.closest("[data-tabs]");
      group.querySelectorAll(".tabs button").forEach(function (t) { t.classList.toggle("on", t === tab); });
      group.querySelectorAll(".tab-panel").forEach(function (p) {
        p.classList.toggle("on", p.id === tab.dataset.panel);
      });
    });
  });

  // Card number: group digits in 4s as you type
  var card = document.querySelector("input[name=card_number]");
  if (card) {
    card.addEventListener("input", function () {
      var digits = card.value.replace(/\D/g, "").slice(0, 16);
      card.value = digits.replace(/(\d{4})(?=\d)/g, "$1 ");
    });
  }
  var expiry = document.querySelector("input[name=expiry]");
  if (expiry) {
    expiry.addEventListener("input", function () {
      var d = expiry.value.replace(/\D/g, "").slice(0, 4);
      expiry.value = d.length > 2 ? d.slice(0, 2) + "/" + d.slice(2) : d;
    });
  }

  // Countdown for the locked quote
  var lock = document.querySelector("[data-expires]");
  if (lock) {
    var end = new Date(lock.dataset.expires).getTime() + (Date.now() - new Date(lock.dataset.now).getTime());
    var tick = function () {
      var left = Math.max(0, Math.floor((end - Date.now()) / 1000));
      lock.textContent = Math.floor(left / 60) + ":" + String(left % 60).padStart(2, "0");
      if (left === 0) {
        lock.closest(".lock-note").innerHTML = "This amount has expired. <a href=''>Refresh</a> to get the current fee.";
        document.querySelectorAll(".pay-btn").forEach(function (b) { b.disabled = true; });
        return;
      }
      setTimeout(tick, 1000);
    };
    tick();
  }

  // Payment still confirming: reload every few seconds
  var poll = document.querySelector("[data-poll]");
  if (poll) {
    setTimeout(function () { window.location.reload(); }, parseInt(poll.dataset.poll, 10) * 1000);
  }

  // Live clock on the bus pass (so staff can tell it isn't a screenshot)
  var clock = document.querySelector(".live-clock span");
  if (clock) {
    var show = function () {
      clock.textContent = new Date().toLocaleTimeString("en-GB");
    };
    show();
    setInterval(show, 1000);
  }
});
