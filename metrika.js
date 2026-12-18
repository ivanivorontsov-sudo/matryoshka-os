/* Yandex.Metrika counter 114858216. Webvisor (Session Replay) is disabled. */
(() => {
  "use strict";
  if (window.__siteMetrikaLoaded) return;
  window.__siteMetrikaLoaded = true;
  const METRIKA_ID = 114858216;
  (function (m, e, t, r, i, k, a) {
    m[i] = m[i] || function () { (m[i].a = m[i].a || []).push(arguments); };
    m[i].l = 1 * new Date();
    for (let j = 0; j < document.scripts.length; j++) {
      if (document.scripts[j].src === r) return;
    }
    k = e.createElement(t);
    a = e.getElementsByTagName(t)[0];
    k.async = 1;
    k.src = r;
    a.parentNode.insertBefore(k, a);
  })(window, document, "script", "https://mc.yandex.ru/metrika/tag.js?id=" + METRIKA_ID, "ym");
  window.ym(METRIKA_ID, "init", {
    ssr: true, webvisor: false, clickmap: true, ecommerce: "dataLayer",
    referrer: document.referrer, url: location.href,
    accurateTrackBounce: true, trackLinks: true
  });
  const addNoscript = () => {
    if (!document.body || document.querySelector('img[src="https://mc.yandex.ru/watch/' + METRIKA_ID + '"]')) return;
    const ns = document.createElement("noscript");
    const div = document.createElement("div");
    const img = document.createElement("img");
    img.src = "https://mc.yandex.ru/watch/" + METRIKA_ID;
    img.style.cssText = "position:absolute; left:-9999px;";
    img.alt = "";
    div.appendChild(img);
    ns.appendChild(div);
    document.body.insertBefore(ns, document.body.firstChild);
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", addNoscript, { once: true });
  else addNoscript();
})();
