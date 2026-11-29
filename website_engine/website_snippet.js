/* CodePath adaptive message snippet. Add to a course or apply page:
 *   <h1 id="cp-hero">Free. About 5 hours a week. Built for busy students.</h1>   (the safe default stays if anything fails)
 *   <script src="website_snippet.js" data-endpoint="https://YOUR-ENGINE-HOST" data-phase="open"></script>
 * Sends only: traffic source (from utm_source / referrer), device type, application phase.
 * No cookies, no personal data. If the engine doesn't answer within 300 ms, the default is kept.
 */
(function () {
  var s = document.currentScript, ep = s.getAttribute("data-endpoint"), phase = s.getAttribute("data-phase") || "open";
  var hero = document.getElementById("cp-hero");
  if (!ep || !hero) return;
  function source() {
    var u = new URLSearchParams(location.search).get("utm_source") || "", r = document.referrer || "";
    var t = (u + " " + r).toLowerCase();
    if (/tiktok/.test(t)) return "tiktok";
    if (/instagram|ig\b/.test(t)) return "instagram";
    if (/creator|youtube|yt\b/.test(t)) return "creator";
    if (/\.edu|partner/.test(t)) return "partner_school";
    if (/google|bing|duckduckgo|search/.test(t)) return "search";
    return "direct";
  }
  var device = /Mobi|Android|iPhone/i.test(navigator.userAgent) ? "mobile" : "desktop";
  var ctl = new AbortController(), timer = setTimeout(function () { ctl.abort(); }, 300);
  fetch(ep + "/variant?source=" + source() + "&device=" + device + "&phase=" + encodeURIComponent(phase), { signal: ctl.signal })
    .then(function (r) { return r.json(); })
    .then(function (v) {
      clearTimeout(timer);
      if (!v || !v.message) return;
      hero.textContent = v.message;
      if (!v.log_id) return;
      document.querySelectorAll("a[href*='apply'], button[data-cp-apply]").forEach(function (el) {
        el.addEventListener("click", function () {
          var body = JSON.stringify({ log_id: v.log_id, applied: 1 });
          if (navigator.sendBeacon) navigator.sendBeacon(ep + "/event", new Blob([body], { type: "application/json" }));
          else fetch(ep + "/event", { method: "POST", headers: { "Content-Type": "application/json" }, body: body });
        }, { once: true });
      });
    })
    .catch(function () { /* keep the default message */ });
})();
