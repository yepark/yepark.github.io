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

  function setupMotion(root) {
    var selector = [
      ".table-wrapper", "div.highlighter-rouge", "ul.stat-grid", "ul.card-grid",
      "ol.steps", ".flow", ".viz-bars", "ul.summary", "pre.mermaid-figure",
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
    if (!reduce && "IntersectionObserver" in window) setupMotion(root);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
