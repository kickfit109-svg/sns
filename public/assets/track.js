/* LINEボタンのURL差し込み・UTM保存・クリック計測（設定は config.js） */
(function () {
  var C = window.PG109_CONFIG || {};
  var dl = (window.dataLayer = window.dataLayer || []);

  /* ---- UTM を保存（同じタブ内のページ移動でも保持） ---- */
  var KEYS = ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "gclid", "fbclid"];
  var utm = {};
  try { utm = JSON.parse(sessionStorage.getItem("pg109_utm") || "{}"); } catch (e) {}
  var q = new URLSearchParams(location.search), fresh = false;
  KEYS.forEach(function (k) { if (q.get(k)) { utm[k] = q.get(k); fresh = true; } });
  if (!utm.utm_source && !fresh && document.referrer) {
    try {
      var h = new URL(document.referrer).hostname;
      if (h !== location.hostname) utm.referrer = h;
    } catch (e) {}
  }
  try { sessionStorage.setItem("pg109_utm", JSON.stringify(utm)); } catch (e) {}

  /* ---- 計測タグの読み込み（IDがあるものだけ） ---- */
  function load(src) { var s = document.createElement("script"); s.async = true; s.src = src; document.head.appendChild(s); }
  if (C.gtmId) {
    dl.push({ "gtm.start": Date.now(), event: "gtm.js" });
    load("https://www.googletagmanager.com/gtm.js?id=" + encodeURIComponent(C.gtmId));
  }
  window.gtag = window.gtag || function () { dl.push(arguments); };
  if (!C.gtmId && (C.ga4Id || C.adsId)) {
    load("https://www.googletagmanager.com/gtag/js?id=" + encodeURIComponent(C.ga4Id || C.adsId));
    gtag("js", new Date());
    if (C.ga4Id) gtag("config", C.ga4Id);
    if (C.adsId) gtag("config", C.adsId);
  }
  if (C.metaPixelId) {
    !function (f, b, e, v, n, t, s) { if (f.fbq) return; n = f.fbq = function () { n.callMethod ? n.callMethod.apply(n, arguments) : n.queue.push(arguments) }; if (!f._fbq) f._fbq = n; n.push = n; n.loaded = !0; n.version = "2.0"; n.queue = []; t = b.createElement(e); t.async = !0; t.src = v; s = b.getElementsByTagName(e)[0]; s.parentNode.insertBefore(t, s) }(window, document, "script", "https://connect.facebook.net/en_US/fbevents.js");
    fbq("init", C.metaPixelId); fbq("track", "PageView");
  }

  /* ---- LINEボタン：URL差し込み＋クリック計測 ---- */
  var src = (utm.utm_source || "").toLowerCase();
  var url = (C.lineUrlBySource && C.lineUrlBySource[src]) || C.lineUrl;
  var btns = document.querySelectorAll("[data-line]");
  for (var i = 0; i < btns.length; i++) {
    if (url) btns[i].setAttribute("href", url);
    btns[i].addEventListener("click", function () {
      var pos = this.getAttribute("data-line") || "unknown";
      var p = { event: "line_click", line_position: pos, page_path: location.pathname };
      for (var k in utm) p[k] = utm[k];
      dl.push(p);
      if (!C.gtmId) {
        if (C.ga4Id) gtag("event", "line_click", { line_position: pos, utm_source: utm.utm_source || "", utm_campaign: utm.utm_campaign || "" });
        if (C.adsId && C.adsLineLabel) gtag("event", "conversion", { send_to: C.adsId + "/" + C.adsLineLabel });
      }
      if (window.fbq) fbq("track", "Contact", { content_name: "line_click", content_category: pos });
    });
  }

  /* ---- Instagramリンクのクリック計測 ---- */
  var igs = document.querySelectorAll("a[href*='instagram.com']");
  for (var g = 0; g < igs.length; g++) {
    if (C.instagramUrl) igs[g].setAttribute("href", C.instagramUrl);
    igs[g].addEventListener("click", function () {
      var pos = this.getAttribute("data-ig") || "link";
      dl.push({ event: "instagram_click", ig_position: pos, page_path: location.pathname });
      if (!C.gtmId && C.ga4Id) gtag("event", "instagram_click", { ig_position: pos });
    });
  }

  /* ---- スマホ追従ボタン：ファーストビューのボタンが見えない時だけ表示 ---- */
  var bar = document.querySelector(".fixbar"), hero = document.querySelector("[data-line='fv']");
  if (bar && hero && "IntersectionObserver" in window) {
    new IntersectionObserver(function (es) { bar.classList.toggle("on", !es[0].isIntersecting); }).observe(hero);
  } else if (bar) { bar.classList.add("on"); }
})();
