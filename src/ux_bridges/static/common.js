/* ux-bridges: what every adapter uses. Load it after ux-bridge.js and before the adapters. */
(function (global) {
  "use strict";
  if (!global.uxBridge) {
    console.error("[ux-bridges] load ux-bridge.js before common.js");
    return;
  }
  var loading = {};

  global.uxBridges = {
    add: function (name, mount) {
      global.uxBridge.register("ux-bridges/" + name, { fills: true, mount: mount });
      global.uxBridge.scan(document);
    },

    // The library that the page has loaded, or else this file, if its hash is right.
    library: function (name, src, hash) {
      // Not every truthy value: an element with this id is a property of window too.
      if (typeof global[name] === "function") return Promise.resolve(global[name]);
      loading[src] = loading[src] || new Promise(function (resolve, reject) {
        var script = document.createElement("script");
        script.src = src;
        script.integrity = hash;
        script.crossOrigin = "anonymous";
        script.onload = function () { resolve(global[name]); };
        script.onerror = function () {
          delete loading[src];
          reject(new Error("not loaded: " + src));
        };
        document.head.appendChild(script);
      });
      return loading[src];
    },

    // Only for screen readers.
    hidden: function () {
      var el = document.createElement("p");
      el.style.cssText = "position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap";
      return el;
    },
  };
})(window);
