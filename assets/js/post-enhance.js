// Small reading aids for posts: language labels on code blocks, a reading
// progress bar, and gentle reveal motion for tables, code and diagrams.
// Everything stays visible without JavaScript, and motion is skipped when
// the reader prefers reduced motion.
(function () {
  "use strict";

  var LANG_NAMES = {
    bash: "Shell", sh: "Shell", shell: "Shell", zsh: "Shell", console: "Terminal",
    text: "Output", plaintext: "Output", python: "Python", py: "Python",
    swift: "Swift", objc: "Objective-C", objective_c: "Objective-C", kotlin: "Kotlin",
    java: "Java", javascript: "JavaScript", js: "JavaScript", typescript: "TypeScript",
    ts: "TypeScript", json: "JSON", yaml: "YAML", yml: "YAML", xml: "XML", html: "HTML",
    css: "CSS", scss: "SCSS", sql: "SQL", c: "C", cpp: "C++", go: "Go", rust: "Rust",
    ruby: "Ruby", diff: "Diff", dockerfile: "Dockerfile", toml: "TOML", ini: "INI",
    groovy: "Groovy", gradle: "Gradle", properties: "Properties", http: "HTTP"
  };

  function labelCodeBlocks(root) {
    var blocks = root.querySelectorAll("div.highlighter-rouge");
    for (var i = 0; i < blocks.length; i++) {
      var block = blocks[i];
      if (block.hasAttribute("data-lang")) continue;
      var match = /(?:^|\s)language-([\w+-]+)/.exec(block.className);
      var key = match ? match[1].toLowerCase() : "";
      if (key === "mermaid") continue;
      block.setAttribute("data-lang", LANG_NAMES[key] || (key ? key.toUpperCase() : "Code"));
    }
  }

  function readingProgress(article) {
    var bar = document.createElement("div");
    bar.className = "reading-progress";
    bar.setAttribute("aria-hidden", "true");
    document.body.appendChild(bar);
    var ticking = false;
    function update() {
      ticking = false;
      var rect = article.getBoundingClientRect();
      var total = rect.height - window.innerHeight;
      var ratio = total > 0 ? Math.min(Math.max(-rect.top / total, 0), 1) : 1;
      bar.style.transform = "scaleX(" + ratio.toFixed(4) + ")";
    }
    function request() {
      if (!ticking) { ticking = true; window.requestAnimationFrame(update); }
    }
    window.addEventListener("scroll", request, { passive: true });
    window.addEventListener("resize", request);
    update();
  }

  function countUp(el) {
    var text = el.textContent;
    var match = /^(\d{1,3}(?:,\d{3})+|\d+)(.*)$/.exec(text);
    if (!match) return;
    var target = parseInt(match[1].replace(/,/g, ""), 10);
    if (!(target > 9)) return;
    var useComma = match[1].indexOf(",") !== -1;
    var suffix = match[2];
    var start = null;
    var duration = 900;
    function format(n) {
      var s = String(n);
      return useComma ? s.replace(/\B(?=(\d{3})+(?!\d))/g, ",") : s;
    }
    function step(ts) {
      if (start === null) start = ts;
      var t = Math.min((ts - start) / duration, 1);
      var eased = 1 - Math.pow(1 - t, 3);
      el.textContent = format(Math.round(target * eased)) + suffix;
      if (t < 1) window.requestAnimationFrame(step); else el.textContent = text;
    }
    window.requestAnimationFrame(step);
  }


  // Logic flow: wraps ol.logic-flow with a small play bar and walks through
  // the steps one at a time, like stepping through code in a debugger.
  var YES = /^(예|네|통과|성공|일치|맞음|같음|있다|yes|true|ok)(\s|:|$)/i;
  var NO = /^(아니오|아니요|실패|불일치|손상|안 맞음|다름|거부|취소|no|false)(\s|:|$)/i;

  function setupLogicFlow(list, reduce, canObserve) {
    var steps = [];
    for (var i = 0; i < list.children.length; i++) {
      if (list.children[i].tagName === "LI") steps.push(list.children[i]);
    }
    if (steps.length < 2) return;
    steps.forEach(function (li, index) {
      var branches = null;
      for (var c = 0; c < li.children.length; c++) {
        if (li.children[c].tagName === "UL") branches = li.children[c];
      }
      if (branches) {
        li.classList.add("lf-decision");
        for (var b = 0; b < branches.children.length; b++) {
          var chip = branches.children[b];
          var t = chip.textContent.replace(/^\s+/, "");
          if (YES.test(t)) chip.classList.add("lf-yes");
          else if (NO.test(t)) chip.classList.add("lf-no");
        }
      }
      if (index === steps.length - 1 && !branches) li.classList.add("lf-end");
    });

    var wrap = document.createElement("div");
    wrap.className = "logic-flow-wrap";
    var bar = document.createElement("div");
    bar.className = "lf-bar";
    var title = document.createElement("span");
    title.className = "lf-title";
    title.textContent = list.getAttribute("data-title") || "로직 흐름";
    var prev = makeButton("◀", "이전 단계");
    var next = makeButton("▶", "다음 단계");
    var play = makeButton("▶ 재생", "처음부터 단계별로 재생");
    play.classList.add("lf-play");
    var count = document.createElement("span");
    count.className = "lf-count";
    count.setAttribute("aria-live", "polite");
    bar.appendChild(title);
    bar.appendChild(count);
    bar.appendChild(prev);
    bar.appendChild(next);
    bar.appendChild(play);
    list.parentNode.insertBefore(wrap, list);
    wrap.appendChild(bar);
    wrap.appendChild(list);
    list.classList.add("lf-ready");

    var current = reduce || !canObserve ? steps.length - 1 : -1;
    var finished = current >= 0;
    var timer = null;

    function makeButton(label, aria) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "lf-btn";
      btn.textContent = label;
      btn.setAttribute("aria-label", aria);
      return btn;
    }
    function render() {
      steps.forEach(function (li, index) {
        li.classList.toggle("lf-done", index < current || (finished && index === current));
        li.classList.toggle("lf-active", index === current);
        li.classList.toggle("lf-pending", index > current);
      });
      count.textContent = (current < 0 ? 0 : current + 1) + " / " + steps.length;
      prev.disabled = current <= 0;
      next.disabled = current >= steps.length - 1;
    }
    function stop() {
      if (timer) { window.clearInterval(timer); timer = null; }
      play.textContent = "↻ 다시 보기";
    }
    function start() {
      stop();
      finished = false;
      current = 0;
      render();
      play.textContent = "■ 멈춤";
      timer = window.setInterval(function () {
        if (current >= steps.length - 1) { finished = true; stop(); render(); return; }
        current += 1;
        render();
      }, 1300);
    }
    play.addEventListener("click", function () { if (timer) { stop(); render(); } else { start(); } });
    prev.addEventListener("click", function () { stop(); finished = false; if (current > 0) current -= 1; render(); });
    next.addEventListener("click", function () { stop(); finished = false; if (current < steps.length - 1) current += 1; render(); });
    render();

    if (!reduce && canObserve) {
      var seen = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          seen.disconnect();
          if (current < 0) start();
        });
      }, { threshold: 0.35 });
      seen.observe(list);
    }
  }

  // Mermaid draws its SVG after this script runs; number the nodes once it does.
  function watchMermaid(figure) {
    function mark() {
      var nodes = figure.querySelectorAll("svg g.node");
      var seq = figure.querySelectorAll("svg .messageText, svg .messageLine0, svg .messageLine1, svg .note, svg .noteText");
      if (!nodes.length && !seq.length) return false;
      for (var i = 0; i < nodes.length; i++) nodes[i].style.setProperty("--lf-i", i);
      // A message is drawn as a text and a line, a note as a box and a text.
      for (var j = 0; j < seq.length; j++) {
        seq[j].classList.add("lf-seq");
        seq[j].style.setProperty("--lf-i", Math.floor(j / 2));
      }
      figure.classList.add("is-drawn");
      return true;
    }
    if (mark() || !("MutationObserver" in window)) return;
    var mo = new MutationObserver(function () { if (mark()) mo.disconnect(); });
    mo.observe(figure, { childList: true, subtree: true });
  }

  function setupMotion(root) {
    var selector = [
      ".table-wrapper", "div.highlighter-rouge", "ul.stat-grid", "ul.card-grid",
      "ol.steps", ".flow", ".logic-flow-wrap", ".viz-bars", "ul.summary", "pre.mermaid-figure",
      ".note", ".tip", ".warning", ".question"
    ].join(",");
    var targets = root.querySelectorAll(selector);
    if (!targets.length) return;
    document.documentElement.classList.add("js-motion");
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var el = entry.target;
        el.classList.add("is-visible");
        observer.unobserve(el);
        if (el.matches("ul.stat-grid")) {
          var nums = el.querySelectorAll("li > strong:first-child");
          for (var i = 0; i < nums.length; i++) countUp(nums[i]);
        }
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    for (var i = 0; i < targets.length; i++) {
      targets[i].classList.add("viz-reveal");
      observer.observe(targets[i]);
    }
  }

  function init() {
    var root = document.querySelector(".main-content");
    if (!root) return;
    labelCodeBlocks(root);
    var diagrams = root.querySelectorAll("code.language-mermaid");
    for (var d = 0; d < diagrams.length; d++) {
      if (diagrams[d].parentElement.tagName === "PRE") diagrams[d].parentElement.classList.add("mermaid-figure");
    }
    var post = root.querySelector(".journal-article--post");
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (post) readingProgress(post);
    var canObserve = "IntersectionObserver" in window;
    var flows = root.querySelectorAll("ol.logic-flow");
    for (var f = 0; f < flows.length; f++) setupLogicFlow(flows[f], reduce, canObserve);
    if (!reduce && canObserve) {
      setupMotion(root);
      var figures = root.querySelectorAll("pre.mermaid-figure");
      for (var m = 0; m < figures.length; m++) watchMermaid(figures[m]);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
