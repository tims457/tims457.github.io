// Interactive homepage banner: click the map, and a ball rolls downhill.
//
// The map and the landscape numbers come from scripts/make_topo.py.
// The motion is gradient descent with momentum: the slope pulls the ball, and
// drag slows it. The ball can roll past a small dip, but it usually stops in
// the nearest valley, which is not always the lowest one.
(function () {
  "use strict";

  var map = document.querySelector(".band-art svg[data-terrain]");
  if (!map) return;

  var band = map.closest(".band");
  var art = map.parentNode;
  var terrain = JSON.parse(map.getAttribute("data-terrain"));

  var GRAVITY = 120000; // How strongly the slope pulls the ball.
  var DRAG = 3.0; //       How quickly the ball loses speed.
  var STEP = 1 / 120; //   Seconds of motion per calculation step.
  var MAX_TIME = 20; //    A ball always stops after this many seconds.
  var BOUNCE = 0.3; //     Speed that remains after the ball hits the map edge.
  var RADIUS = 7.5;
  var FADE = 5000; //      Milliseconds for an earlier path to disappear.

  // ---- Landscape ----

  // Slope of the depth at one point. Depth is the negative of the sum of the
  // peaks in make_landscape.py, so this is the slope of that sum with the sign changed.
  function slope(x, y) {
    var tx = terrain.trend[0], ty = terrain.trend[1], th = terrain.trend[2], tw = terrain.trend[3];
    var t = th * Math.exp(-((x - tx) * (x - tx) + (y - ty) * (y - ty)) / (2 * tw * tw));
    var gx = (t * (x - tx)) / (tw * tw);
    var gy = (t * (y - ty)) / (tw * tw);
    terrain.peaks.forEach(function (p) {
      var dx = x - p[0], dy = y - p[1];
      if (Math.abs(dx) > terrain.reach || Math.abs(dy) > terrain.reach) return;
      var along = p[3], across = p[4], cos = p[5], sin = p[6];
      var u = dx * cos + dy * sin, w = -dx * sin + dy * cos;
      var g = p[2] * Math.exp(-0.5 * ((u * u) / (along * along) + (w * w) / (across * across)));
      gx += g * ((u * cos) / (along * along) - (w * sin) / (across * across));
      gy += g * ((u * sin) / (along * along) + (w * cos) / (across * across));
    });
    return [gx, gy];
  }

  // ---- Motion ----

  // The part of the map that is on the screen, in map units. A ball stays inside.
  function visibleArea() {
    var box = art.getBoundingClientRect();
    var toMap = map.getScreenCTM().inverse();
    var a = new DOMPoint(box.left, box.top).matrixTransform(toMap);
    var b = new DOMPoint(box.right, box.bottom).matrixTransform(toMap);
    return {
      left: Math.max(0, a.x) + RADIUS,
      right: Math.min(terrain.width, b.x) - RADIUS,
      top: Math.max(0, a.y) + RADIUS,
      bottom: Math.min(terrain.height, b.y) - RADIUS,
    };
  }

  function clamp(value, low, high) {
    return Math.min(high, Math.max(low, value));
  }

  // Move the ball by one step. Set ball.done when it comes to rest.
  function advance(ball, area) {
    var g = slope(ball.x, ball.y);
    ball.vx += (-GRAVITY * g[0] - DRAG * ball.vx) * STEP;
    ball.vy += (-GRAVITY * g[1] - DRAG * ball.vy) * STEP;
    var x = ball.x + ball.vx * STEP;
    var y = ball.y + ball.vy * STEP;
    ball.x = clamp(x, area.left, area.right);
    ball.y = clamp(y, area.top, area.bottom);
    if (ball.x !== x) ball.vx *= -BOUNCE;
    if (ball.y !== y) ball.vy *= -BOUNCE;
    ball.time += STEP;

    if (ball.time >= MAX_TIME) {
      ball.done = true;
    } else if (ball.time > 0.3 && Math.hypot(ball.vx, ball.vy) < 6) {
      g = slope(ball.x, ball.y);
      ball.done = atEdge(ball, area) || Math.hypot(g[0], g[1]) < 0.00025;
    }
  }

  function atEdge(ball, area) {
    return ball.x === area.left || ball.x === area.right || ball.y === area.top || ball.y === area.bottom;
  }

  // ---- Drawing ----

  var SVG = "http://www.w3.org/2000/svg";

  function element(name, attributes, parent) {
    var node = document.createElementNS(SVG, name);
    Object.keys(attributes).forEach(function (key) {
      node.setAttribute(key, attributes[key]);
    });
    parent.appendChild(node);
    return node;
  }

  // Balls go on a second layer, so the fade behind the title does not hide them.
  var layer = element("svg", {
    class: "balls",
    viewBox: map.getAttribute("viewBox"),
    preserveAspectRatio: map.getAttribute("preserveAspectRatio"),
    "aria-hidden": "true",
  }, art);

  var balls = [];
  var running = false;
  var still = window.matchMedia("(prefers-reduced-motion: reduce)");

  function draw(ball) {
    ball.points.push(ball.x.toFixed(1) + "," + ball.y.toFixed(1));
    ball.trail.setAttribute("points", ball.points.join(" "));
    ball.dot.setAttribute("cx", ball.x);
    ball.dot.setAttribute("cy", ball.y);
  }

  // Make an earlier path disappear slowly, then remove it. Its ball continues to
  // roll while it fades.
  function fade(ball) {
    if (ball.fading) return;
    ball.fading = true;
    var animation = ball.group.animate([{ opacity: 1 }, { opacity: 0 }], { duration: FADE, fill: "forwards" });
    animation.onfinish = function () {
      layer.removeChild(ball.group);
      balls.splice(balls.indexOf(ball), 1);
    };
  }

  function frame(now) {
    var moving = false;
    balls.forEach(function (ball) {
      if (ball.done) return;
      // Limit the catch-up time, for example after the tab was in the background.
      var due = ball.last === null ? STEP : Math.min((now - ball.last) / 1000, 0.1);
      ball.last = now;
      for (ball.owed += due; ball.owed >= STEP && !ball.done; ball.owed -= STEP) {
        advance(ball, ball.area);
      }
      draw(ball);
      if (!ball.done) moving = true;
    });
    running = moving;
    if (running) window.requestAnimationFrame(frame);
  }

  function drop(x, y) {
    var area = visibleArea();
    var group = element("g", {}, layer);
    var ball = {
      x: clamp(x, area.left, area.right),
      y: clamp(y, area.top, area.bottom),
      vx: 0, vy: 0, time: 0, owed: 0, last: null, done: false,
      area: area, group: group, points: [],
    };
    ball.trail = element("polyline", { class: "trail" }, group);
    element("circle", { class: "start", cx: ball.x, cy: ball.y, r: 3.5 }, group);
    ball.dot = element("circle", { class: "ball", r: RADIUS }, group);
    draw(ball);

    balls.forEach(fade);
    balls.push(ball);

    if (still.matches) {
      // Reduced motion: show the full path at once.
      while (!ball.done) {
        advance(ball, area);
        draw(ball);
      }
      return;
    }
    if (!running) {
      running = true;
      window.requestAnimationFrame(frame);
    }
  }

  // ---- Input ----

  band.addEventListener("click", function (event) {
    var box = art.getBoundingClientRect();
    // On narrow screens the title is below the map. A click there does nothing.
    if (event.clientY > box.bottom || event.clientX < box.left || event.clientX > box.right) return;
    var point = new DOMPoint(event.clientX, event.clientY).matrixTransform(map.getScreenCTM().inverse());
    drop(point.x, point.y);
  });

  // The keyboard control is the map only. A button role on the whole banner would
  // hide the page heading from screen readers.
  art.addEventListener("keydown", function (event) {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    var area = visibleArea();
    drop(area.left + Math.random() * (area.right - area.left), area.top + Math.random() * (area.bottom - area.top));
  });

  art.tabIndex = 0;
  art.setAttribute("role", "button");
  art.setAttribute("aria-label", "Drop a ball on the map. It rolls to a low point.");
  band.classList.add("is-live");
})();
