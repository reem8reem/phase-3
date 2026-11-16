(function () {
  // ---------- animated background ----------
  var c = document.getElementById('bromelia-canvas');
  if (c) {
    var ctx = c.getContext('2d');
    var W = 0, H = 0, tx = 0, ty = 0, px = 0, py = 0;
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var stars = [], houses = [];
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    function rnd(a, b) { return a + Math.random() * (b - a); }

    function resize() {
      W = window.innerWidth; H = window.innerHeight;
      c.width = W * dpr; c.height = H * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    resize();
    window.addEventListener('resize', resize);
    window.addEventListener('mousemove', function (e) {
      tx = e.clientX / W - 0.5; ty = e.clientY / H - 0.5;
    });

    var i, nStars = Math.round((W * H) / 9000), nHouses = 14;
    for (i = 0; i !== nStars; i++) {
      stars.push({ x: rnd(0, W), y: rnd(0, H), r: rnd(0.6, 2.2), v: rnd(0.1, 0.5),
                   t: rnd(0, 6.28), d: rnd(0.01, 0.04), z: rnd(0.3, 1.5) });
    }
    for (i = 0; i !== nHouses; i++) {
      houses.push({ x: rnd(0, W), y: rnd(0, H), s: rnd(10, 26), v: rnd(0.15, 0.45),
                    a: rnd(0.08, 0.22), r: rnd(-0.4, 0.4), rv: rnd(-0.003, 0.003), z: rnd(0.5, 2) });
    }

    function drawHouse(h) {
      var s = h.s;
      ctx.save();
      ctx.translate(h.x + px * 40 * h.z, h.y + py * 40 * h.z);
      ctx.rotate(h.r);
      ctx.globalAlpha = h.a;
      ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(-s, 0); ctx.lineTo(-s, s); ctx.lineTo(s, s); ctx.lineTo(s, 0);
      ctx.lineTo(0, -s); ctx.closePath(); ctx.stroke();
      ctx.strokeRect(-s * 0.25, s * 0.35, s * 0.5, s * 0.65);
      ctx.restore();
    }

    function frame() {
      px += (tx - px) * 0.05; py += (ty - py) * 0.05;
      ctx.clearRect(0, 0, W, H);
      var k, s, h, a;
      for (k = 0; k !== stars.length; k++) {
        s = stars[k];
        s.t += s.d; s.y -= s.v;
        if (s.y < -5) { s.y = H + 5; s.x = rnd(0, W); }
        a = 0.35 + 0.65 * Math.abs(Math.sin(s.t));
        ctx.globalAlpha = a;
        ctx.fillStyle = '#E9DEFF';
        ctx.shadowColor = '#B79CF5'; ctx.shadowBlur = 8;
        ctx.beginPath();
        ctx.arc(s.x + px * 30 * s.z, s.y + py * 30 * s.z, s.r, 0, 6.2832);
        ctx.fill();
      }
      ctx.shadowBlur = 0;
      for (k = 0; k !== houses.length; k++) {
        h = houses[k];
        h.y -= h.v; h.r += h.rv;
        if (h.y < -60) { h.y = H + 60; h.x = rnd(0, W); }
        drawHouse(h);
      }
      ctx.globalAlpha = 1;
      if (!reduce) { window.requestAnimationFrame(frame); }
    }
    frame();
  }

  // ---------- role switcher ----------
  var roles = document.getElementById('b-roles');
  if (roles) {
    var btns = roles.querySelectorAll('.b-role');
    var label = document.getElementById('b-login-label');
    var hidden = document.getElementById('b-role-input');
    Array.prototype.forEach.call(btns, function (b, idx) {
      b.addEventListener('click', function () {
        Array.prototype.forEach.call(btns, function (x) { x.classList.remove('active'); });
        b.classList.add('active');
        roles.style.setProperty('--i', idx);
        label.textContent = b.getAttribute('data-label');
        hidden.value = b.getAttribute('data-role');
      });
    });
  }

  // ---------- show / hide password ----------
  var tg = document.getElementById('b-toggle');
  var pw = document.getElementById('b-password');
  if (tg && pw) {
    tg.addEventListener('click', function () {
      var show = pw.type === 'password';
      pw.type = show ? 'text' : 'password';
      tg.textContent = show ? 'Hide' : 'Show';
    });
  }
})();
