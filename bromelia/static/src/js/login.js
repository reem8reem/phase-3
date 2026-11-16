(function () {
  // ---------- role switcher ----------
  var roles = document.getElementById('c-roles');
  if (roles) {
    var btns = roles.querySelectorAll('.c-role');
    var label = document.getElementById('c-login-label');
    var hidden = document.getElementById('c-role-input');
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
  var tg = document.getElementById('c-toggle');
  var pw = document.getElementById('c-password');
  if (tg && pw) {
    tg.addEventListener('click', function () {
      pw.type = pw.type === 'password' ? 'text' : 'password';
    });
  }
})();
