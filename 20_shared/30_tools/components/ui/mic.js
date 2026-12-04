// 用途：輸入框旁的語音輸入鈕（Web Speech API）。
// 結束碼：無（瀏覽器腳本）。
/* mic.js：給輸入框旁加語音輸入鈕（Web Speech API，zh-TW；不支援則不加鈕）；純 JS、不載外部、免 ESM
 * 用法：<script src="mic.js"></script>，在 input／textarea 加 data-mic 即自動接（動態新增也會接）；或 attachMic(el)
 * 樣式：components.css 的 .mic；錄音中 aria-pressed="true"；結果插入游標處並觸發 input 事件
 * 連續聽寫：按 1 次開始，瀏覽器自行結束即自動續聽，再按才停；file:// 頁瀏覽器每次問權限，改由本機 http 開
 * 編輯：只替換本句未定稿區段，不重寫整框；念時使用者打字、刪字、移游標即落定現區段，下句插在當下游標處 */
(function () {
  'use strict';
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var MOD = { Shift: 1, Control: 1, Alt: 1, Meta: 1, CapsLock: 1 };

  function attachMic(el) {
    if (!SR || !el || el.dataset.micOn || !el.parentNode) return null;
    el.dataset.micOn = '1';
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'mic';
    btn.textContent = '語音';
    btn.setAttribute('aria-label', '語音輸入');
    btn.setAttribute('aria-pressed', 'false');
    el.insertAdjacentElement('afterend', btn);

    // want：使用者按開未按停；running：辨識進行中（start 至 end）
    // seg：本句未定稿區段在框內起點，-1＝下筆結果插游標處；mid：該區段現文字
    // used：本輪辨識已定稿處理的結果數；skip：used 起已落定入框的文字（使用者動手時），後續結果去此前綴只插新增字
    var rec = null, want = false, running = false, seg = -1, mid = '', used = 0, skip = '', self = false;

    function settle() { seg = -1; skip += mid; mid = ''; }
    function fire() { self = true; try { el.dispatchEvent(new Event('input', { bubbles: true })); } finally { self = false; } }
    function onResult(ev) {
      var res = ev.results, fin = '', tmp = '', i = used, v = el.value;
      // 框遭外部改動（程式清空等）致區段對不上：落定，改插游標處
      if (seg >= 0 && v.slice(seg, seg + mid.length) !== mid) settle();
      for (; i < res.length && res[i].isFinal; i++) fin += res[i][0].transcript;
      var k = i;
      for (; i < res.length; i++) tmp += res[i][0].transcript;
      if (skip) {
        var n = skip.length;
        if ((fin + tmp).slice(0, n) === skip) {
          if (n <= fin.length) { fin = fin.slice(n); skip = ''; } else { tmp = tmp.slice(n - fin.length); skip = skip.slice(fin.length); fin = ''; }
        } else if (k === used) {
          return; // 辨識改寫已落定的字：等定稿
        } else {
          fin = ''; skip = ''; // 定稿與落定不符：以框現值為準，捨該段
        }
      }
      if (seg < 0) {
        if (!fin && !tmp) { used = k; return; }
        var a = el.selectionStart == null ? v.length : el.selectionStart;
        var b = el.selectionEnd == null ? a : Math.max(a, el.selectionEnd);
        seg = a; mid = ''; v = v.slice(0, a) + v.slice(b);
      }
      el.value = v.slice(0, seg) + fin + tmp + v.slice(seg + mid.length);
      var p = seg + fin.length + tmp.length;
      try { el.setSelectionRange(p, p); } catch (e) { /* 非文字型 */ }
      seg += fin.length; mid = tmp; used = k;
      fire();
    }
    function off() { want = false; settle(); btn.setAttribute('aria-pressed', 'false'); el.focus(); }
    function begin() { used = 0; skip = ''; seg = -1; mid = ''; rec.start(); running = true; }
    function make() {
      var r = new SR();
      r.lang = 'zh-TW'; r.interimResults = true; r.continuous = true;
      r.onresult = onResult;
      // 無權限、無麥克風：不續聽，免無限重試
      r.onerror = function (ev) {
        var c = ev && ev.error;
        if (c === 'not-allowed' || c === 'service-not-allowed' || c === 'audio-capture') want = false;
      };
      // 自行結束：現區段照框現值落定；未按停即以同一物件續聽
      r.onend = function () {
        running = false; settle();
        if (!want) { off(); return; }
        try { begin(); } catch (err) { off(); }
      };
      return r;
    }

    // 使用者動手（非本程式觸發的 input、按鍵、輸入法、游標移離區段尾）：落定現區段，以框現值與游標為新基準
    function user() { if (want) settle(); }
    function moved() {
      if (!want || seg < 0) return;
      var p = seg + mid.length;
      if (el.selectionStart !== p || el.selectionEnd !== p) settle();
    }
    el.addEventListener('input', function () { if (!self) user(); });
    el.addEventListener('keydown', function (ev) { if (!MOD[ev.key]) user(); });
    el.addEventListener('compositionstart', user);
    el.addEventListener('select', moved);
    el.addEventListener('mouseup', moved);

    btn.addEventListener('click', function () {
      if (want) { want = false; if (running) { try { rec.stop(); } catch (e) { off(); } } else off(); return; }
      want = true; settle();
      btn.setAttribute('aria-pressed', 'true');
      if (running) return; // 前次停止尚未結束：onend 依 want 續聽
      try { rec = rec || make(); begin(); } catch (err) { off(); }
    });
    return btn;
  }

  function scan(root) {
    if (!SR) return;
    var list = (root || document).querySelectorAll('[data-mic]');
    for (var i = 0; i < list.length; i++) attachMic(list[i]);
  }

  window.attachMic = attachMic;
  if (!SR) return;
  function start() {
    scan(document);
    new MutationObserver(function () { scan(document); }).observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
